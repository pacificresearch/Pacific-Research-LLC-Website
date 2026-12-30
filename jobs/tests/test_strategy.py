"""Strategy v3 (Andrew 12/30): allocation, comp normalization, equity, seniority, genuine international scope,
lanes, resume versions and the gate."""
from jobbot import strategy as S


def J(title, employer="Acme", desc="", **kw):
    return {"title": title, "employer": employer, "description": desc, "country": "united states", **kw}


def test_allocation_matches_spec():
    a = S.allocate(20)
    assert a == {"ir": 6, "defense": 4, "vc_health_ai": 4, "intl_bd": 3, "ghs": 2, "clinical": 1}
    assert sum(S.allocate(37).values()) == 37
    assert abs(sum(S.LANES.values()) - 1.0) < 1e-9


def test_comp_normalization_hourly_monthly_annual():
    assert S.annualize(27, None) == 27 * 2080
    assert S.annualize(50, "hour") == 104000
    assert S.annualize(9000, "month") == 108000
    assert S.annualize(150000, None) == 150000
    c = S.comp(J("Ops", salary_min=25, salary_max=27))
    assert c["annual_max"] == 27 * 2080 and c["label"] == "advertised"
    c = S.comp(J("Ops", desc="The base salary range for this role is $165,000 - $210,000 USD per year."))
    assert (c["annual_min"], c["annual_max"]) == (165000, 210000) and c["label"] == "text"
    c = S.comp(J("Ops", desc="Pay: $45/hour to $55/hour."))
    assert c["annual_max"] == 55 * 2080
    c = S.comp(J("Ops", desc="We raised $200 million in our Series C."))
    assert c["label"] == "unknown"


def test_equity_confirmed_vs_speculative_vs_health_equity():
    assert S.equity(J("Ops", "Tennr", "Competitive salary + equity and benefits"))["status"] == "confirmed"
    assert S.equity(J("Ops", "Startup", "You will receive stock options.", source="vc_a16z"))["status"] == "confirmed"
    assert S.equity(J("Ops", "Startup", "Great team.", source="vc_a16z"))["status"] == "speculative"
    # 'health equity' / DEI language is not compensation
    assert S.equity(J("Ops", "Startup", "We champion health equity and diversity, equity and inclusion.",
                      source="vc_a16z"))["status"] == "speculative"
    assert S.equity(J("Program Officer", "Gates Foundation", "equity grant"))["status"] == "not_applicable"
    assert S.equity(J("Ops", "Furniture Co", "Great benefits."))["status"] == "none"
    assert S.equity(J("Ops", "Google"))["status"] == "rsu_likely"
    assert S.equity(J("AE", "X", "Uncapped commission and annual bonus", source="vc_x"))["uncapped"]


def test_seniority_priority_and_exclusions():
    for t in ["Senior Manager, Government Partnerships", "Associate Director, Global Programs", "Program Officer",
              "Country Director - Kenya", "Chief of Staff", "Deputy Director, Policy", "Strategic Advisor"]:
        assert S.seniority(t)["level"] == "priority", t
    for t in ["Clinical Research Coordinator II", "Biomedical Technician", "Administrative Assistant",
              "Junior Analyst", "Research Assistant", "Entry-Level Operations Associate", "Policy Intern"]:
        assert S.seniority(t)["level"] == "excluded", t
    assert S.seniority("Program Manager, Coordination Office")["level"] == "priority"   # manager overrides
    assert S.seniority("VP, Operations")["level"] == "stretch"


def test_domestic_clinical_research_is_never_international():
    desc = ("Join a global leader in clinical research with offices in 60 countries worldwide. Coordinate the "
            "site's oncology trials in Boston.")
    j = J("Clinical Research Manager", "IQVIA", desc)
    assert not S.international(j)["genuine"]
    assert S.lane(j) == "clinical"
    # a truly abroad posting is international regardless of title
    assert S.international({**j, "country": "switzerland"})["genuine"]


def test_genuine_international_signals():
    j = J("Program Manager, International Partnerships", "Anduril",
          "Work with foreign ministries of defense and allied partners across the Indo-Pacific; frequent "
          "international travel.")
    assert S.international(j)["genuine"]
    assert S.lane(j) == "defense"
    j = J("Senior Analyst, Political Risk", "Teneo", "Cover geopolitical developments for corporate clients.")
    assert S.lane(j) == "ir"


def test_lanes_and_resume_versions():
    cases = [
        (J("Director, Clinical Operations", "Echo", "trial", source="vc_a16z"), "vc_health_ai"),
        (J("Senior Clinical Trial Manager", "Formation Bio"), "clinical"),
        (J("Humanitarian Operations Manager", "IRC"), "ghs"),
        (J("Program Officer, Global Health", "Gates Foundation"), "ghs"),
        (J("Partnerships Lead, EMEA", "Glean", "Expand into new markets across Europe and the Middle East."),
         "intl_bd"),
        (J("Government Programs Manager", "Palantir"), "defense"),
        (J("Chief of Staff", "Abridge", "healthcare AI"), "vc_health_ai"),
        (J("Warehouse Operations Manager", "Bob's Furniture"), "other"),
    ]
    for job, ln in cases:
        assert S.lane(job) == ln, (job["title"], S.lane(job))
    assert S.resume_version(J("Partnerships Lead, EMEA"), "intl_bd") == "partnerships_bd"
    assert S.resume_version(J("Chief of Staff"), "vc_health_ai") == "exec_program_ops"
    assert S.resume_version(J("Program Officer"), "ir") == "intl_affairs"
    assert S.resume_version(J("Senior Clinical Trial Manager"), "clinical") == "clinical_leadership"
    assert set(S.RESUME_VERSIONS) == {"intl_affairs", "natsec_defense", "global_health_security", "healthtech_ai",
                                      "partnerships_bd", "exec_program_ops", "clinical_leadership"}


def test_gate_floor_review_queue_and_holds():
    ev = S.evaluate(J("Operations Manager", "Startup", "salary range $90,000 - $110,000", source="vc_a16z"), 60, 60)
    assert S.gate({"title": "Operations Manager"}, ev)[0] == "reject"
    ir = J("Program Officer, Foreign Policy", "Carnegie Endowment",
           "Advance diplomacy and multilateral cooperation. Salary range $85,000 - $100,000 per year.")
    ev = S.evaluate(ir, 60, 60)
    assert ev["lane"] == "ir"
    assert S.gate(ir, ev)[0] == "review"
    crc = J("Clinical Research Coordinator II", "Stanford University")
    assert S.gate(crc, S.evaluate(crc, 60, 60))[0] == "reject"
    other = J("Warehouse Operations Manager", "Furniture Co")
    assert S.gate(other, S.evaluate(other, 60, 60))[0] == "hold"


def test_priority_rewards_comp_equity_and_seniority():
    hi = S.evaluate(J("Senior Manager, Government Partnerships", "Anduril",
                      "Base salary $190,000 - $240,000 plus equity. Work with allied ministries of defense."), 65, 65)
    lo = S.evaluate(J("Operations Specialist", "Acme Logistics", "Base salary $121,000 - $125,000."), 65, 65)
    assert hi["v3_score"] > lo["v3_score"] + 15
    assert hi["equity"]["status"] == "confirmed"
    r = S.rescore(hi, 90, 90)
    assert r["v3_score"] > hi["v3_score"]


def test_tracks_registered_for_every_resume_version():
    from jobbot import tracks
    for v in S.RESUME_VERSIONS:
        assert v in tracks.SPECS and tracks.SPECS[v]["family"] in ("clinical", "program", "international")
    assert not set(S.RESUME_VERSIONS) & set(tracks.TRACKS)   # legacy allocation untouched


def test_verify_classifies_aggregators():
    from jobbot import verify
    assert verify.classify("https://www.ziprecruiter.com/c/x/job") == "aggregator"
    assert verify.classify("https://jobs.a16z.com/jobs/abc") == "aggregator"
    assert verify.classify("https://job-boards.greenhouse.io/anduril/jobs/1") == "greenhouse"
    live, detail = verify.check({"apply_url": "https://www.indeed.com/viewjob?jk=1"}, stamp=False)
    assert live is False and "aggregator" in detail


def test_regressions_from_live_pool():
    # "$180B+ annually" and "$60M+ raised" are not pay; a bare small number is never an hourly rate in free text
    assert S.comp(J("CTM", desc="Conditions cost the healthcare system $180B+ annually. Backed by $60M+."))["label"] == "unknown"
    assert S.lane(J("Senior Program Manager - Disaster Recovery", "Segment", source="vc_x")) != "ghs"
    assert S.lane(J("Research Program Manager & Partnerships, RL Capabilities", "OpenAI")) != "clinical"
    assert S.lane(J("Global Regulatory Strategy Lead", "Isomorphic Labs", "regulatory agencies in Europe and Asia",
                    source="vc_x")) != "ir"
    from jobbot.pipeline import _emp_key
    assert _emp_key("Anduril Industries") == _emp_key("Anduril") and _emp_key("Scale AI") == _emp_key("Scale")


def test_function_exclusions_and_site_manager():
    for t in ["Sr. BIE, Global Customer Operations", "Software Engineer, Government", "Research Scientist"]:
        assert S.gate(J(t), S.evaluate(J(t), 60, 60))[0] == "reject", t
    assert S.gate(J("Technical Program Manager, AI"), S.evaluate(J("Technical Program Manager, AI"), 60, 60))[0] != "reject"
    assert S.lane(J("Data Center Hardware Operations Site Manager", "Baseten", source="vc_x")) != "clinical"
    assert S.comp(J("CTM", desc="Competitive salary. $1K learning and development budget annually."))["label"] == "unknown"


def test_inspector_excluded_and_government_title_is_defense():
    assert S.seniority("Quality Inspector")["level"] == "excluded"
    assert S.lane(J("Enablement Lead, Government", "OpenAI")) == "defense"
    assert S.lane(J("Local Government Affairs Manager, Texas", "Zipline")) != "defense"
