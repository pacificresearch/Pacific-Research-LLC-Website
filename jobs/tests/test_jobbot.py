"""Run:  cd jobs && python -m unittest discover -s tests -v

Uses a temporary JOBBOT_HOME and the fictional profile.example.yaml — never your data,
never a real employer site (the executor tests run against local HTML fixtures).
"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
JOBS = HERE.parent
TMP = tempfile.mkdtemp(prefix="jobbot_test_")
os.environ["JOBBOT_HOME"] = TMP
shutil.copy(JOBS / "profile.example.yaml", Path(TMP) / "profile.yaml")

import yaml  # noqa: E402

from jobbot import application_tracker as db  # noqa: E402
from jobbot import approval_queue, eligibility, email_monitor, job_scoring, pipeline, reporting  # noqa: E402
from jobbot.config import load_config, load_yaml  # noqa: E402
from jobbot.evidence import fact_guard, lexicon, profile  # noqa: E402
from jobbot.job_normalization import classify_location, fingerprint, normalize, parse_salary  # noqa: E402

FACTS = {"citizenships": ["united states"], "clearance": "none", "languages": {"english": "native"},
         "licenses": ["acrp-pm", "acrp-cp", "cbet"], "degrees": ["ma", "ba"], "years_professional": 8,
         "sponsor_monitoring_years": 0}


def raw(**kw):
    base = {"source": "test", "source_job_id": kw.pop("sid", "1"), "employer": "Acme Bio", "title": "Clinical Trial Manager",
            "location": "Irvine, CA", "description": "Manage clinical trials. " * 50,
            "job_url": "https://job-boards.greenhouse.io/acme/jobs/1", "apply_url": "https://job-boards.greenhouse.io/acme/jobs/1"}
    base.update(kw)
    return base


def fresh_db():
    db.reset_connection()
    for f in Path(TMP).glob("jobbot.sqlite*"):
        f.unlink()
    db.connect()


class Normalization(unittest.TestCase):
    def test_salary(self):
        self.assertEqual(parse_salary("The range is $120,000 - $150,000 per year")["salary_max"], 150000)
        self.assertEqual(parse_salary("$55-$65 per hour")["salary_min"], 55 * 2080)
        self.assertEqual(parse_salary("€70.000 - €85.000")["salary_currency"], "EUR")
        self.assertEqual(parse_salary("no money here"), {})
        self.assertEqual(parse_salary("The estimated salary range is 58,680 to 96,166 USD annually")["salary_max"], 96166)
        self.assertEqual(parse_salary("Salary Range: $79,800.00 - $139,600.00")["salary_max"], 139600)

    def test_location(self):
        self.assertEqual(classify_location("Irvine, CA")[0], "united states")
        self.assertEqual(classify_location("Remote")[1], 1)
        self.assertEqual(classify_location("Geneva, Switzerland")[0], "switzerland")
        self.assertEqual(classify_location("São Paulo, Brazil")[0], "brazil")

    def test_fingerprint_dedupes_across_sources(self):
        self.assertEqual(fingerprint("Acme Bio", "Clinical Trial Manager (Remote)", "Irvine, CA"),
                         fingerprint("ACME BIO", "clinical trial manager", "irvine ca"))

    def test_html_escaped(self):
        j = normalize(raw(description="&lt;p&gt;Active RN&amp;nbsp;required&lt;/p&gt;"))
        self.assertNotIn("&lt;", j["description"])


class StateMachine(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_dedupe_and_one_application_per_job(self):
        j1, new1 = db.upsert_job(normalize(raw(sid="a")))
        j2, new2 = db.upsert_job(normalize(raw(sid="b", source="other")))  # same opening elsewhere
        self.assertTrue(new1)
        self.assertFalse(new2)
        self.assertEqual(j1, j2)
        self.assertEqual(db.connect().execute("SELECT COUNT(*) FROM applications").fetchone()[0], 1)

    def test_illegal_transition(self):
        jid, _ = db.upsert_job(normalize(raw()))
        aid = db.app_by_job(jid)["id"]
        with self.assertRaises(db.TransitionError):
            db.transition(aid, "SUBMITTED")

    def test_submitted_requires_evidence(self):
        jid, _ = db.upsert_job(normalize(raw()))
        aid = db.app_by_job(jid)["id"]
        for s in ("SCREENED", "QUALIFIED", "MATERIALS_READY", "AWAITING_APPROVAL", "SUBMITTING"):
            db.transition(aid, s)
        with self.assertRaises(db.TransitionError):
            db.transition(aid, "SUBMITTED", "no proof")
        db.transition(aid, "SUBMITTED", "ok", confirmation="Thank you for applying", submitted_at=db.now())
        self.assertEqual(db.submitted_today(), 1)

    def test_crash_recovery_never_resubmits(self):
        jid, _ = db.upsert_job(normalize(raw()))
        aid = db.app_by_job(jid)["id"]
        for s in ("SCREENED", "QUALIFIED", "MATERIALS_READY", "AWAITING_APPROVAL", "SUBMITTING"):
            db.transition(aid, s)
        att = db.start_attempt(aid, "submit")
        db.mark_submit_clicked(att)  # process dies right after clicking
        db.recover()
        self.assertEqual(db.app(aid)["status"], "CONFIRMATION_PENDING")
        from jobbot.application_executor import execute
        db.transition(aid, "NEEDS_HUMAN_ACTION")
        db.update_app(aid, approved_at=db.now())
        self.assertIn("never resubmit", execute(aid, "submit")["outcome"])

    def test_recovery_before_click_returns_to_approval(self):
        jid, _ = db.upsert_job(normalize(raw()))
        aid = db.app_by_job(jid)["id"]
        for s in ("SCREENED", "QUALIFIED", "MATERIALS_READY", "AWAITING_APPROVAL", "SUBMITTING"):
            db.transition(aid, s)
        db.recover()
        self.assertEqual(db.app(aid)["status"], "AWAITING_APPROVAL")


class Eligibility(unittest.TestCase):
    def check(self, desc, title="Program Manager", country="united states"):
        return eligibility.screen({"title": title, "description": desc, "country": country}, FACTS)

    def test_clearance(self):
        self.assertEqual(self.check("Active Secret clearance required.")["eligibility"], "fail")
        self.assertEqual(self.check("Must have the ability to obtain a Secret clearance.")["eligibility"], "review")
        self.assertEqual(self.check("Ability to obtain a Public Trust.")["eligibility"], "pass")

    def test_license(self):
        self.assertEqual(self.check("Active RN license required.")["eligibility"], "fail")
        self.assertEqual(self.check("PMP preferred.")["eligibility"], "pass")

    def test_language(self):
        self.assertEqual(self.check("Fluency in Portuguese is required.")["eligibility"], "fail")
        r = self.check("Spanish proficiency is a plus.")
        self.assertEqual(r["eligibility"], "pass")

    def test_years(self):
        self.assertEqual(self.check("Minimum 15 years of experience required.")["eligibility"], "fail")
        self.assertEqual(self.check("Requires 5+ years of experience.")["eligibility"], "pass")
        self.assertEqual(self.check("Bachelor's and 12 years of experience, or Master's and 6 years of experience required."
                                    )["eligibility"], "pass")

    def test_citizenship(self):
        self.assertEqual(self.check("Applicants must be citizens of Kenya.", country="kenya")["eligibility"], "fail")
        self.assertEqual(self.check("Must be a U.S. citizen.")["eligibility"], "pass")

    def test_cra_monitoring_gap(self):
        r = self.check("2 years of independent monitoring experience required.", title="Clinical Research Associate II")
        self.assertEqual(r["eligibility"], "review")

    def test_good_score_never_overrides_fail(self):
        job = normalize(raw(description="Clinical trial GCP CRO sponsor NIH. Active Top Secret clearance required. " * 20))
        el = eligibility.screen(job, FACTS)
        sc = job_scoring.score(job, el, load_config(), load_yaml("search.yaml"), {}, set())
        self.assertEqual(el["eligibility"], "fail")
        self.assertEqual(sc["score"], 0)


class Scoring(unittest.TestCase):
    def test_category_and_geo(self):
        terms, cfg = load_yaml("search.yaml"), load_config()
        a = normalize(raw(title="Clinical Trial Manager", location="Irvine, CA"))
        c = normalize(raw(title="Health Program Officer", location="Geneva, Switzerland"))
        self.assertEqual(job_scoring.categorize(a, terms), "A")
        self.assertEqual(job_scoring.categorize(c, terms), "C")
        el = {"eligibility": "pass", "eligibility_reasons": []}
        sa = job_scoring.score(a, el, cfg, terms, {}, set())
        self.assertEqual(sa["subscores"]["geo"], 82)  # major city (remote > hybrid > major cities)
        r = job_scoring.score(normalize(raw(sid="r", location="Remote")), el, cfg, terms, {}, set())
        h = job_scoring.score(normalize(raw(sid="h", location="Boston, MA (Hybrid)")), el, cfg, terms, {}, set())
        self.assertGreater(r["subscores"]["geo"], h["subscores"]["geo"])
        self.assertGreater(h["subscores"]["geo"], sa["subscores"]["geo"])
        self.assertEqual(sa["salary"]["label"], "estimated")

    def test_weights_sum(self):
        self.assertAlmostEqual(sum(job_scoring.WEIGHTS.values()), 1.0)


class Materials(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_fact_guard(self):
        self.assertEqual(fact_guard("Coordinated enrollment for 300 participants."), [])
        self.assertTrue(fact_guard("Managed 4,000 participants."))
        self.assertTrue(fact_guard("PMP-certified leader fluent in French."))

    def test_resume_and_cover(self):
        from jobbot import cover_letter_builder, resume_builder
        job = normalize(raw(description="Our mission is to bring clinical trials to every patient everywhere we work. "
                                        "Requires REDCap and enrollment experience. Please include a cover letter."))
        jid, _ = db.upsert_job(job)
        res = resume_builder.build(1, dict(db.job(jid)), "clinical")
        self.assertTrue(Path(res["pdf"]).exists() and Path(res["docx"]).exists())
        man = json.loads((Path(res["pdf"]).parent / "resume_manifest.json").read_text())
        self.assertEqual(man["sha256"], res["sha256"])
        need, why = cover_letter_builder.needed(job, "A", 90)
        self.assertTrue(need)
        cov = cover_letter_builder.build(1, dict(db.job(jid)), "clinical")
        self.assertIn("Acme Bio", Path(cov["txt"]).read_text())

    def test_pipeline_end_to_end(self):
        db.upsert_job(normalize(raw(sid="x1", title="Senior Clinical Trial Manager",
                                    description="Manage clinical trials with CROs and sponsors under GCP. REDCap, enrollment, "
                                                "recruitment, protocol, IRB, NIH, decentralized, infectious disease. "
                                                "Salary $130,000 - $160,000. " * 3, posted_date=db.today())))
        db.upsert_job(normalize(raw(sid="x2", title="Clinical Research Nurse", location="Boston, MA",
                                    description="Active RN license required.")))
        st = pipeline.qualify(use_semantic=False)
        self.assertEqual(st["failed_eligibility"], 1)
        sl = pipeline.shortlist()
        ids = [r["id"] for r in sl["clinical"]]   # v3: lane-allocated shortlist (senior clinical lane)
        self.assertTrue(ids)
        from unittest import mock
        with mock.patch("jobbot.verify.check", return_value=(True, "test")):
            pipeline.prepare(ids)
        self.assertEqual(db.app(ids[0])["resume_version"], "clinical_leadership")
        self.assertEqual(db.app(ids[0])["status"], "AWAITING_APPROVAL", db.app(ids[0])["status_reason"])
        self.assertTrue(Path(db.app(ids[0])["resume_path"]).exists())
        rep = reporting.daily_report({})
        self.assertIn("Category breakdown", rep)


class ApprovalAndEmail(unittest.TestCase):
    def setUp(self):
        fresh_db()
        jid, _ = db.upsert_job(normalize(raw(employer="Formation Bio", title="Clinical Operations Manager")))
        self.aid = db.app_by_job(jid)["id"]
        for s in ("SCREENED", "QUALIFIED", "MATERIALS_READY", "AWAITING_APPROVAL"):
            db.transition(self.aid, s)

    def test_review_mode_refuses_unapproved_submit(self):
        from jobbot.application_executor import execute
        self.assertIn("not approved", execute(self.aid, "submit")["outcome"])

    def test_auto_submit_requires_track_record(self):
        with self.assertRaises(PermissionError):
            approval_queue.authorize_auto_submit("I authorize automatic submission of standard applications")

    def test_email_confirmation_and_rejection(self):
        for s in ("SUBMITTING", "CONFIRMATION_PENDING"):
            db.transition(self.aid, s)
        email_monitor.ingest({"message_id": "m1", "sender": "no-reply@formationbio.com",
                              "subject": "Thank you for applying to Formation Bio",
                              "body": "We have received your application for Clinical Operations Manager."})
        self.assertEqual(db.app(self.aid)["status"], "SUBMITTED")
        email_monitor.ingest({"message_id": "m2", "sender": "talent@formationbio.com", "subject": "Your application",
                              "body": "Unfortunately we are moving forward with other candidates for the Clinical "
                                      "Operations Manager role at Formation Bio."})
        self.assertEqual(db.app(self.aid)["status"], "REJECTED")
        self.assertEqual(email_monitor.ingest({"message_id": "m2"}), {"duplicate": True})


class Guards(unittest.TestCase):
    def test_degree_tiered_experience(self):
        from jobbot import eligibility
        job = {"title": "Senior Global Program Manager", "employer": "Amgen", "location": "Remote", "country": "united states",
               "description": "Basic Qualifications: Doctorate degree and 2 years of Relevant experience OR Master's degree and 4 years "
                              "of Relevant experience OR Bachelor's degree and 6 years of Relevant experience OR Associate's degree "
                              "and 10 years of Relevant experience OR High school diploma / GED and 12 years of Relevant experience"}
        facts = {"citizenships": ["united states"], "degrees": ["ma", "ba"], "years_professional": 8, "languages": {"english": "native"}}
        el = eligibility.screen(job, facts)
        exp = [r for r in el["eligibility_reasons"] if r["check"] == "experience"]
        self.assertTrue(exp and exp[0]["outcome"] == "pass" and exp[0]["detail"].startswith("4 years"), exp)

    def test_classification_edge_cases(self):
        from jobbot.application_executor.guards import classify, match_option
        self.assertEqual(classify("Have you managed sponsor-initiated clinical trials?*")[0], "unknown")
        self.assertEqual(classify("Will you require visa sponsorship?")[1], "requires_sponsorship")
        self.assertEqual(classify("Full name ✱")[1], "full_name")
        # Medtronic 12/1: an AI-screening notice mentioning "opt-out" is a consent, not an OPT visa question
        self.assertEqual(classify("AI-Assisted Recruitment Notice You have the right to opt-out of this AI review. "
                                  "Do you permit the use of AI tools to assist in reviewing your application?")[1],
                         "consent_choice")
        self.assertEqual(classify("Are you currently on OPT or a STEM extension?")[1], "visa_status_na")
        self.assertEqual(classify("Start date month*")[1], "education_dates")
        self.assertEqual(classify("Do you consent to receiving text messages?")[1], "sms_consent")
        self.assertEqual(classify("I certify the information is true and correct")[1], "truth_certification")
        self.assertEqual(classify("I agree to the arbitration terms")[1], "attestation")
        self.assertEqual(match_option("No", ["Select...", "Yes", "No"]), "No")
        self.assertIsNone(match_option("Maybe", ["Yes", "No"]))

    def test_routes(self):
        from jobbot.application_executor import route
        self.assertEqual(route({"apply_url": "https://wd1.myworkdaysite.com/recruiting/x/y/job/z/apply"}), "workday")
        self.assertEqual(route({"apply_url": "https://jobs.lever.co/a/b/apply"}), "lever")
        self.assertEqual(route({"apply_url": "https://www.linkedin.com/jobs/view/1"}), "linkedin")

    def test_deadline(self):
        r = eligibility.screen({"title": "x", "description": "Applications close on January 5, 2026.",
                                "country": "united states"}, FACTS)
        self.assertEqual(r["eligibility"], "fail")


class CredentialsAndHarvest(unittest.TestCase):
    def test_password_strength_and_storage(self):
        from jobbot import credentials
        pw = credentials.generate_password()
        self.assertEqual(len(pw), 16)
        self.assertTrue(any(c.isupper() for c in pw) and any(c.islower() for c in pw) and any(c.isdigit() for c in pw))
        self.assertTrue(any(c in credentials.SYMBOLS for c in pw))
        c1, new1 = credentials.get_or_create("https://acme.wd1.myworkdayjobs.com/x/job/1", "a@example.com")
        c2, new2 = credentials.get_or_create("https://acme.wd1.myworkdayjobs.com/other", "a@example.com")
        self.assertTrue(new1)
        self.assertFalse(new2)
        self.assertEqual(c1["password"], c2["password"])  # one account per portal host
        f = credentials._file()
        self.assertEqual(oct(f.stat().st_mode)[-3:], "600")
        csvp = credentials.export_chrome_csv()
        self.assertIn("name,url,username,password,note", open(csvp).read())

    def test_workday_dates(self):
        from jobbot.application_executor.adapters.workday import parse_dates
        self.assertEqual(parse_dates("Nov 2021 - Feb 2026"), ((11, 2021), (2, 2026), False))
        self.assertEqual(parse_dates("Mar 2026 - Present"), ((3, 2026), None, True))

    def test_parse_board_urls(self):
        from jobbot.job_discovery.web_search import parse
        self.assertEqual(parse("https://job-boards.greenhouse.io/pfm/jobs/1")["slug"], "pfm")
        self.assertEqual(parse("https://jobs.lever.co/alimentiv-2/abc")["slug"], "alimentiv-2")
        self.assertIsNone(parse("https://jobs.lever.co/jobgether/abc"))  # aggregator
        wd = parse("https://georgetown.wd1.myworkdayjobs.com/en-US/Georgetown_Admin_Careers/job/x")
        self.assertEqual((wd["tenant"], wd["wd"], wd["site"]), ("georgetown", "wd1", "Georgetown_Admin_Careers"))
        self.assertIsNone(parse("https://www.careerbuilder.com/job/x"))


class Executor(unittest.TestCase):
    """Drives local HTML forms with the real Playwright code path."""

    @classmethod
    def setUpClass(cls):
        try:
            from playwright.sync_api import sync_playwright  # noqa
        except ImportError:
            raise unittest.SkipTest("playwright not installed")

    def setUp(self):
        fresh_db()
        from jobbot import cover_letter_builder, resume_builder
        jid, _ = db.upsert_job(normalize(raw()))
        self.aid = db.app_by_job(jid)["id"]
        res = resume_builder.build(self.aid, dict(db.job(jid)), "clinical")
        db.update_app(self.aid, resume_path=res["pdf"])
        self.job = dict(db.job(jid))

    def _run(self, html_extra="", answers=None, submit=False):
        import glob
        from playwright.sync_api import sync_playwright
        from jobbot.application_executor import Blocked, verify
        from jobbot.application_executor.adapters import base
        d = Path(tempfile.mkdtemp())
        (d / "form.html").write_text((HERE / "fixtures/gh_form.html").read_text().replace("<!--EXTRA-->", html_extra))
        shutil.copy(HERE / "fixtures/thanks.html", d / "thanks.html")
        pr = dict(profile())
        pr["approved_answers"] = dict(pr["approved_answers"], **(answers or {}))
        with sync_playwright() as pw:
            kw = {}
            c = glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome")
            if c:
                kw["executable_path"] = c[0]
            b = pw.chromium.launch(**kw)
            page = b.new_page()
            page.goto((d / "form.html").as_uri())
            try:
                log = base.run_form(page, self.job, pr, db.app(self.aid), d)
            except Blocked as e:
                b.close()
                return "blocked", e.reasons
            vals = {l["key"]: l["value"] for l in log}
            if submit:
                page.locator("button[type=submit]").click()
                res = verify(page, d)
                b.close()
                return res["state"], vals
            b.close()
            return "filled", vals

    def test_blocks_without_approved_answers(self):
        state, reasons = self._run()
        self.assertEqual(state, "blocked")
        self.assertTrue(any("legally authorized us not approved" in r for r in reasons))
        self.assertTrue(any("sponsorship not approved" in r for r in reasons))

    def test_fills_with_approved_answers_and_confirms(self):
        state, vals = self._run(answers={"legally_authorized_us": "Yes", "requires_sponsorship": "No"}, submit=True)
        self.assertEqual(state, "confirmed")

    def test_fill_values(self):
        state, vals = self._run(answers={"legally_authorized_us": "Yes", "requires_sponsorship": "No"})
        self.assertEqual(state, "filled")
        self.assertEqual(vals["first_name"], "Jordan")
        self.assertNotIn("how_did_you_hear", vals)  # optional
        self.assertEqual(vals["legally_authorized_us"], "Yes")
        self.assertTrue(vals["resume"].startswith("<file:"))

    def test_attestation_and_custom_question_block(self):
        extra = ('<label for="att">I certify that the information provided is true and correct *</label>'
                 '<input type="checkbox" id="att" name="q9" required>'
                 '<label for="why">Why do you want to work at Acme? *</label><textarea id="why" name="q10" required></textarea>')
        state, reasons = self._run(extra, answers={"legally_authorized_us": "Yes", "requires_sponsorship": "No"})
        self.assertEqual(state, "blocked")
        # truthfulness certification is only signed when the profile's policy allows it (example profile: not set)
        self.assertTrue(any("certification" in r for r in reasons))

    def test_captcha_is_not_bypassed(self):
        extra = '<iframe src="https://hcaptcha.com/challenge" style="width:300px;height:150px"></iframe>'
        state, reasons = self._run(extra, answers={"legally_authorized_us": "Yes", "requires_sponsorship": "No"})
        self.assertEqual(state, "blocked")
        self.assertTrue(any("CAPTCHA" in r for r in reasons))

    def test_optional_disclosures_skipped_required_declined(self):
        ok = {"legally_authorized_us": "Yes", "requires_sponsorship": "No"}
        opt = ('<label for="g">Gender</label><select id="g" name="eeo_gender"><option>Select</option><option>Male</option>'
               '<option>Female</option><option>Decline to self-identify</option></select>')
        state, vals = self._run(opt, answers=ok)
        self.assertEqual(state, "filled")
        self.assertNotIn("gender", vals)  # optional -> left blank
        self.assertNotIn("linkedin", vals)  # optional non-core field -> skipped
        req = ('<label for="v">Veteran status *</label><select id="v" name="vet" required><option>Select</option>'
               '<option>I am a protected veteran</option><option>I am not a protected veteran</option>'
               '<option>I don\'t wish to answer</option></select>')
        state, vals = self._run(req, answers=ok)
        self.assertEqual(vals["veteran_status"], "I don't wish to answer")
        nodecl = ('<label for="d">Disability *</label><select id="d" name="dis" required><option>Select</option>'
                  '<option>Yes</option><option>No</option></select>')
        state, reasons = self._run(nodecl, answers=ok)
        self.assertEqual(state, "blocked")


class WorkAuthClassifyTest(unittest.TestCase):
    def test_work_authorization_not_misread_as_sponsorship(self):
        from jobbot.application_executor.guards import classify
        q = ("Do you currently have legal authorization to work for any employer in the United States? (For example but "
             "not limited to: US Citizen, Green Card Holder, Employer Sponsored Visa Holder, EAD Card Holder)")
        assert classify(q) == ("sensitive", "legally_authorized_us")
        q2 = ("In the future will you request or require BMS sponsorship for employment-based immigration support? "
              "(For example but not limited to: H-1B, STEM OPT, EAD, TN Visa)")
        assert classify(q2) == ("sensitive", "requires_sponsorship")

    def test_work_authorization_scoped_to_us(self):
        from jobbot.application_executor.guards import scope_work_auth as sc
        us, br, unk = {"country": "united states"}, {"country": "brazil", "location": "BRA-Remote"}, {"country": "", "location": ""}
        # Syneos #166 (Canada) and #956 (Brazil): must never reuse the US "Yes"
        self.assertEqual(sc("legally_authorized_us", "Are you legally authorized to work in Canada?", unk), "legally_authorized_us_foreign")
        self.assertEqual(sc("legally_authorized_us", "Are you legally authorized to work in the country in which this "
                            "position is located?", br), "legally_authorized_us_foreign")
        self.assertEqual(sc("requires_sponsorship", "Will you require sponsorship for employment visa status?", unk),
                         "requires_sponsorship_unknown_country")
        self.assertEqual(sc("legally_authorized_us", "Are you legally authorized to work in the country in which this "
                            "position is posted?", us), "legally_authorized_us")
        self.assertEqual(sc("legally_authorized_us", "Are you legally authorized to work for this Company in the US?", unk),
                         "legally_authorized_us")
        self.assertEqual(sc("salary_expectation", "Desired salary in Canada", unk), "salary_expectation")

    def test_plain_consent_vs_fact_claim(self):
        from jobbot.application_executor.guards import is_plain_consent
        self.assertTrue(is_plain_consent("Yes, I have read and consent to the terms and conditions"))
        # Andrew 12/15: boilerplate truth sign-offs are approved; fact claims and legal waivers still stop
        self.assertTrue(is_plain_consent("I certify that the information provided is true and correct"))
        self.assertFalse(is_plain_consent("I certify I have never been convicted of a felony"))
        self.assertFalse(is_plain_consent("I agree to resolve all disputes through binding arbitration"))
        self.assertFalse(is_plain_consent("I acknowledge that I am not a current employee"))

    def test_years_option(self):
        from jobbot.application_executor.guards import years_option
        o = ["Less than 1 year", "1-3 years", "4-7 years", "8+ years"]
        self.assertEqual(years_option("About 8 years. From Jan 2018 ...", o), "8+ years")
        self.assertEqual(years_option("5 years", o), "4-7 years")
        self.assertEqual(years_option("0.5 years", o), "Less than 1 year")
        self.assertEqual(years_option("about 8 years", ["0-2", "3-5", "6-10", "10+"]), "6-10")

    def test_source_documentation_is_not_how_did_you_hear(self):
        from jobbot.application_executor.guards import classify
        self.assertNotEqual(classify("Do you have experience working on source documentation?*")[1], "how_did_you_hear")
        self.assertEqual(classify("Source")[1], "how_did_you_hear")

    def test_pronoun_us_is_not_united_states(self):
        from jobbot.application_executor.guards import scope_work_auth as sc
        l = ("To obtain or maintain employment eligibility, will you now or in the future require work sponsorship to work "
             "in the country you are applying for? (Please ask us if you are uncertain.)")
        self.assertEqual(sc("requires_sponsorship", l, {"country": "ireland"}), "requires_sponsorship_foreign")
        self.assertEqual(sc("requires_sponsorship", l, {"country": "united states"}), "requires_sponsorship")
        self.assertEqual(sc("legally_authorized_us", "Are you authorized to work in the US?", {"country": ""}), "legally_authorized_us")


class AvatureAdapterTest(unittest.TestCase):
    """Avature (UCLA Health) helpers — pure functions, no browser, fictional profile values."""
    PR = {"contact": {"name": "Pat Example", "phone": "555.010.0000", "email": "pat@example.com", "location": "Orange, CA",
                      "linkedin": "linkedin.com/in/x"},
          "application_email": "apply@example.com",
          "address": {"line1": "1 Main St", "city": "Orange", "state": "California", "postal_code": "92867"},
          "prior_employers": ["Stanford"],
          "answer_policy": {"skip_optional": True, "decline_disclosures": True, "accept_consents": True,
                            "e_sign_when_all_answers_from_profile": True},
          "approved_answers": {"sms_consent": "Yes"},
          "experience": [{"title": "Operations Manager", "org": "Example Group LLC", "dates": "Mar 2026 - Present",
                          "bullets": [{"text": "Ran the business."}, {"text": "Priced bids."}]},
                         {"title": "Coordinator", "org": "Stanford University Department of Medicine",
                          "dates": "Nov 2021 - Feb 2026", "bullets": [{"text": "A" * 50}, {"text": "B" * 50}]}],
          "education_structured": [{"school": "Chapman University", "degree": "Master's Degree",
                                    "discipline": "International Studies", "start": "2016-08", "end": "2018-06"}],
          "education": ["MA, International Studies | Chapman University, Orange, CA",
                        "Certificate in Pre-Medicine and General Sciences with Distinction | UCLA Extension, Los Angeles, CA"]}
    JOB = {"id": 1, "employer": "UCLA Health", "title": "Clinical Research Coordinator", "apply_url": ""}

    @staticmethod
    def f(label, type_="select", options=("Select an option", "No", "Yes"), required=True, **kw):
        return dict({"name": "9", "label": label, "type": type_, "options": list(options), "values": list(options),
                     "required": required, "value": "", "desc": "", "checked": []}, **kw)

    def test_route_and_apply_url(self):
        from jobbot.application_executor import route
        from jobbot.application_executor.adapters import avature as av
        u = "https://uclahealth.avature.net/careers/JobDetail/Clinical-Research-Coordinator/34559"
        self.assertEqual(route({"apply_url": u}), "avature")
        self.assertEqual(av.apply_url(u), "https://uclahealth.avature.net/careers/ApplicationMethods?jobId=34559")
        self.assertEqual(av.apply_url("https://uclahealth.avature.net/careers/ApplicationMethods?jobId=33561"),
                         "https://uclahealth.avature.net/careers/ApplicationMethods?jobId=33561")

    def test_cv_rows(self):
        from jobbot.application_executor.adapters import avature as av
        roles = self.PR["experience"]
        self.assertEqual(av.match_role("Stanford University Department of Medici", "Coordinator", roles, set()), 1)
        self.assertIsNone(av.match_role("Some Other Co", "Barista", roles, set()))
        self.assertEqual(av._role_dates(roles[0]), ("2026-03", None, True))
        self.assertEqual(av._role_dates(roles[1]), ("2021-11", "2026-02", False))
        self.assertEqual(av.duties_text(roles[1], limit=60), "- " + "A" * 50)  # cut at a bullet boundary
        edu = av.education_entries(self.PR)
        self.assertEqual([e["school"] for e in edu], ["Chapman University", "UCLA Extension"])
        self.assertEqual(edu[1]["discipline"], "Pre-Medicine and General Sciences")
        self.assertEqual(av.match_school("California State University Long Beach",
                                         [{"school": "California State University, Long Beach"}], set()), 0)

    def test_answers_follow_the_guards(self):
        from jobbot.application_executor.adapters import avature as av
        a = lambda f, pr=self.PR: av._answer(f, self.JOB, pr, "step")  # noqa: E731
        self.assertEqual(a(self.f("Are you currently an employee of UCLA Health?"))[:2], ("select", "No"))
        self.assertEqual(a(self.f("Do you have a legal middle name?", options=["", "Yes"]))[0], "block")  # never guessed
        pr2 = dict(self.PR, approved_answers={"sms_consent": "Yes", "legal_middle_name": "No"})
        self.assertEqual(a(self.f("Do you have a legal middle name?", options=["", "Yes"]), pr2)[0], "clear")
        self.assertEqual(a(self.f("I agree to receive text messages from UCLA Health"))[:2], ("select", "Yes"))
        self.assertEqual(a(self.f("Email", "email", ()))[:2], ("fill", "apply@example.com"))
        ack = self.f("I acknowledge", "checkbox", ("",), desc="I acknowledge that I have read the Privacy Policy and consent.")
        self.assertEqual(a(ack)[0], "check")
        fact = self.f("I attest", "checkbox", ("",), desc="I certify that I have never been convicted of a felony.")
        self.assertEqual(a(fact)[0], "block")
        vet = self.f("Veteran Status", options=["Select", "I am a protected veteran", "I do not wish to self-identify"])
        self.assertEqual(a(vet)[:2], ("select", "I do not wish to self-identify"))
        self.assertEqual(a(self.f("Gender", required=False, options=["Male", "Female"]))[0], "skip")
        self.assertEqual(a(self.f("Do you hold an active RN license in California?"))[0], "block")
        self.assertEqual(a(self.f("Password", "password", ()))[0], "password")


if __name__ == "__main__":
    unittest.main()
