"""Career tracks (Andrew 12/18 recalibration).

A track decides three things for a posting: which resume version is built (distinct headline,
summary, role order, bullet budget and curated competencies — all text from data/profile.yaml
`tracks`, never invented), how the posting ranks, and which outcome bucket it is measured in.

Track priors encode the strategy; `adaptive_adjustment()` moves them with observed outcomes
(interviews vs. rejections/silence per track) so the allocation follows what employers actually
reward rather than what looks logical on paper.
"""
from __future__ import annotations

import functools
import re

from . import outcomes

# family = which bullet variants / cover-letter family the track draws on
SPECS = {
    "research_pm": {"family": "clinical", "label": "Clinical research project/program manager, supervisor, research ops",
                    "order": ["prg", "su", "oaw", "usaf", "choc"],
                    "per_role": {"prg": 2, "su": 7, "oaw": 2, "usaf": 1, "choc": 0},
                    "prg_set": "pm", "su_subtitle": True, "prior": 10},
    "senior_crc": {"family": "clinical", "label": "Senior / lead / CRC III-IV, research nurse-equivalent coordinator",
                   "order": ["su", "prg", "choc", "oaw", "usaf"],
                   "per_role": {"prg": 2, "su": 8, "choc": 2, "oaw": 1, "usaf": 1},
                   "prg_set": "crc", "su_subtitle": True, "prior": 8},
    "crc": {"family": "clinical", "label": "Routine CRC I/II, research assistant/associate",
            "order": ["su", "prg", "choc", "oaw", "usaf"],
            "per_role": {"prg": 2, "su": 8, "choc": 2, "oaw": 1, "usaf": 1},
            "prg_set": "crc", "su_subtitle": True, "prior": -12},
    "clinical_ops_industry": {"family": "clinical", "label": "Industry clinical ops: CTM, CRA, study/site manager",
                              "order": ["prg", "su", "oaw", "usaf", "choc"],
                              "per_role": {"prg": 2, "su": 8, "oaw": 1, "usaf": 1, "choc": 0},
                              "prg_set": "pm", "su_subtitle": True, "prior": -8},
    "healthcare_program": {"family": "program", "label": "Healthcare program/operations manager, research administration",
                           "order": ["prg", "su", "oaw", "usaf", "choc"],
                           "per_role": {"prg": 2, "su": 5, "oaw": 3, "usaf": 2, "choc": 1},
                           "prg_set": "pm", "su_subtitle": True, "prior": 2},
    "htm": {"family": "program", "label": "Healthcare technology management / biomedical / clinical engineering",
            "order": ["prg", "usaf", "oaw", "su", "choc"],
            "per_role": {"prg": 2, "usaf": 4, "oaw": 3, "su": 3, "choc": 1},
            "prg_set": "bio", "su_subtitle": False, "prior": 4},
    "international": {"family": "international", "label": "Global health / international program",
                      "order": ["prg", "su", "oaw", "usaf", "choc"],
                      "per_role": {"prg": 2, "su": 4, "oaw": 3, "usaf": 3, "choc": 1},
                      "prg_set": "pm", "su_subtitle": False, "prior": 0},
    # --- v3 resume versions (Andrew 12/30); text in data/profile.yaml `tracks`, chosen by strategy.resume_version
    "intl_affairs": {"family": "international", "label": "International Affairs and Diplomacy",
                     "order": ["prg", "oaw", "usaf", "su", "choc"],
                     "per_role": {"prg": 2, "oaw": 3, "usaf": 3, "su": 3, "choc": 0},
                     "prg_set": "pm", "su_subtitle": False, "prior": 0, "v3": True},
    "natsec_defense": {"family": "international", "label": "National Security and Defense",
                       "order": ["usaf", "prg", "oaw", "su", "choc"],
                       "per_role": {"usaf": 4, "prg": 2, "oaw": 3, "su": 2, "choc": 0},
                       "prg_set": "pm", "su_subtitle": False, "prior": 0, "v3": True},
    "global_health_security": {"family": "international", "label": "Global Health Security",
                               "order": ["oaw", "prg", "su", "usaf", "choc"],
                               "per_role": {"oaw": 3, "prg": 2, "su": 3, "usaf": 3, "choc": 2},
                               "prg_set": "pm", "su_subtitle": False, "prior": 0, "v3": True},
    "healthtech_ai": {"family": "program", "label": "Healthcare Technology and AI",
                      "order": ["prg", "su", "usaf", "oaw", "choc"],
                      "per_role": {"prg": 2, "su": 5, "usaf": 2, "oaw": 2, "choc": 1},
                      "prg_set": "tech", "su_subtitle": True, "prior": 0, "v3": True},
    "partnerships_bd": {"family": "program", "label": "Strategic Partnerships and Business Development",
                        "order": ["prg", "su", "oaw", "usaf", "choc"],
                        "per_role": {"prg": 2, "su": 4, "oaw": 3, "usaf": 2, "choc": 0},
                        "prg_set": "bd", "su_subtitle": False, "prior": 0, "v3": True},
    "exec_program_ops": {"family": "program", "label": "Executive and Program Operations",
                         "order": ["prg", "su", "oaw", "usaf", "choc"],
                         "per_role": {"prg": 2, "su": 5, "oaw": 3, "usaf": 2, "choc": 1},
                         "prg_set": "pm", "su_subtitle": False, "prior": 0, "v3": True},
    "clinical_leadership": {"family": "clinical", "label": "Clinical Research Leadership",
                            "order": ["su", "prg", "oaw", "usaf", "choc"],
                            "per_role": {"su": 8, "prg": 2, "oaw": 2, "usaf": 1, "choc": 0},
                            "prg_set": "pm", "su_subtitle": True, "prior": 0, "v3": True},
}
V3_TRACKS = tuple(k for k, v in SPECS.items() if v.get("v3"))
TRACKS = tuple(k for k in SPECS if k not in V3_TRACKS)   # legacy tracks (outcome measurement + allocation)

RESEARCH_RX = re.compile(r"research|clinical trial|trials\b|study|studies|\bcrc\b|irb|protocol")
COMPELLING_CRC_RX = re.compile(r"infectious|covid|long covid|pasc|vaccine|decentralized|remote trial|pragmatic|"
                               r"platform trial|nih[- ]funded|multi-?site|emergency medicine|trauma|pediatric emergency")


def _research_heavy(text: str) -> bool:
    """Description is about running clinical research, not a passing mention of 'research'/'study'."""
    return len(re.findall(r"clinical (trial|research|stud)|\birb\b|protocol|investigator|sponsor", text)) >= 4


def track_for(job: dict, category: str | None = None) -> str:
    title = job.get("title") or ""
    t = title.lower()
    text = (title + " " + (job.get("description") or "")[:6000]).lower()
    if category in ("C", "F") or (job.get("country") or "united states") not in ("", "united states"):
        return "international"
    base = outcomes.track(title)
    etype = outcomes.employer_type(job.get("employer") or "")
    if base == "htm" or re.search(r"biomed|clinical engineering|\bhtm\b|healthcare technology|\bbmet\b|medical instrumentation", t) or (
            re.search(r"service (operations )?manager|field (service )?engineer|service engineer", t)
            and re.search(r"medical (equipment|device|imaging)|biomed|imaging|clinical engineering|preventa?tive maintenance", text)):
        return "htm"   # 12/21: "Biomed Services Manager" / OEM service managers were falling to healthcare_program
    if re.search(r"clinical research professional|research service clinical professional|research services? professional", t):
        return "senior_crc"   # 12/26: CU "Open Rank Clinical Research Professional (Intermediate - Principal)" fell to research_pm
    if base == "cra_monitor":
        return "clinical_ops_industry"
    if base in ("pm_manager", "supervisor_lead"):
        if etype in ("cro", "industry_other") and re.search(r"clinical (trial|study|operations)|\bctm\b|site", t):
            return "clinical_ops_industry"
        return "research_pm" if RESEARCH_RX.search(t) or _research_heavy(text) else "healthcare_program"
    if base in ("crc_senior", "regulatory_quality", "data_analyst"):
        return "senior_crc"
    if base == "crc_routine":
        return "crc"
    if base == "program_other":
        return "research_pm" if RESEARCH_RX.search(t) else "healthcare_program"
    return "healthcare_program"


def compelling_crc(job: dict) -> bool:
    """A routine CRC posting is only worth sending when the science/setting matches his record."""
    text = ((job.get("title") or "") + " " + (job.get("description") or "")[:8000]).lower()
    return len(set(COMPELLING_CRC_RX.findall(text))) >= 2


@functools.lru_cache(maxsize=1)
def observed() -> dict:
    """Per-track counts from real employer responses: {track: (interviews, decided)}."""
    stats: dict = {}
    for r in outcomes.rows():
        job = {"title": r["title"], "employer": r["employer"]}
        tr = track_for(job)
        i, n = stats.get(tr, (0, 0))
        if r["outcome"] == "interview":
            i += 1
        if r["outcome"] in ("interview", "rejected", "silent_21d"):
            n += 1
        stats[tr] = (i, n)
    return stats


def adaptive_adjustment(track: str) -> float:
    """Interview-likelihood points: strategic prior blended with observed conversion.

    Beta-binomial with a 3% baseline interview rate and pseudo-count 20; the observed part is
    scaled so a track converting at ~3x baseline gains ~+10 and one at zero with 40+ decided
    data points loses ~-8. The prior's weight shrinks as real data accumulates.
    """
    prior = SPECS.get(track, {}).get("prior", 0)
    i, n = observed().get(track, (0, 0))
    base, k = 0.03, 20.0
    post = (i + base * k) / (n + k)
    observed_pts = max(-10.0, min(12.0, (post / base - 1.0) * 5.0))
    w_obs = n / (n + 30.0)
    return round((1 - w_obs) * prior + w_obs * observed_pts, 1)


CUT_TRACKS = ("crc", "clinical_ops_industry")

# Andrew 12/23 RESUME RULES (supersede the 12/20 clinical title): the PRG role is "Operations Manager" on every
# resume, cover letter and form (profile experience title). Each resume carries ONE of his five approved PRG bullet
# sets, picked by posting (prg_set_for); coordinator (CRC) tracks list Stanford first and PRG lower.
STANFORD_SUBTITLE = "(Lead CRC, ACTIV-6)"
PRG_SET_RX = {
    "bio": r"biomed|medical (equipment|device)|clinical engineering|\bhtm\b|\bbmet\b|medical instrumentation|field (service )?engineer|imaging",
    "tech": r"\bai\b|artificial intelligence|machine learning|automation|informatics|digital health|health ?tech|software|data science",
    "bd": r"business development|\bsales\b|account (manager|executive)|partnerships? (manager|lead)|market access",
    "crc": r"coordinator|\bcrc\b|regulatory|compliance",
    "pm": r"project manager|program manager|trial manager|operations manager|\bmanager\b|director",
}


def prg_set_for(job: dict, default: str = "pm") -> str:
    """The closest of Andrew's five PRG bullet sets: the track default, moved by the posting title (strong) and
    description (weak)."""
    title = (job.get("title") or "").lower()
    desc = (job.get("description") or "")[:8000].lower()
    score = {k: (4.0 if k == default else 0.0) for k in PRG_SET_RX}
    for k, rx in PRG_SET_RX.items():
        if re.search(rx, title):
            score[k] += 5
        score[k] += min(3, len(re.findall(rx, desc)) * 0.5)
    return max(score, key=lambda k: (score[k], k == default))


def allocation(total: int = 25) -> dict[str, int]:
    """Suggested daily application mix by track (exploration floor 1 for every non-routine track)."""
    scores = {t: max(0.5, 10 + adaptive_adjustment(t)) for t in TRACKS if t != "international"}
    s = sum(scores.values())
    mix = {t: max(1, round((total - 5) * v / s)) for t, v in scores.items()}
    obs = observed()
    for t in mix:   # an untested track explores at most 3/day until it has 10 decided outcomes
        if obs.get(t, (0, 0))[1] < 10:
            mix[t] = min(mix[t], 3)
    mix["international"] = 5   # Andrew's standing quota
    # Andrew 12/20 (AskUserQuestion): routine CRC (0/34) and industry CRA (0/22) are cut to zero;
    # biomed / HTM / field service engineering goes to 5/day regardless of the exploration cap.
    for t in CUT_TRACKS:
        mix[t] = 0
    mix["htm"] = 5
    return mix


def summary() -> str:
    obs = observed()
    lines = ["Track allocation (prior blended with observed interview rate):"]
    for t in TRACKS:
        i, n = obs.get(t, (0, 0))
        lines.append(f"  {t:22} interviews {i}/{n} decided  adj {adaptive_adjustment(t):+5.1f}  "
                     f"-> {allocation().get(t, 0)}/day  ({SPECS[t]['label']})")
    return "\n".join(lines)


if __name__ == "__main__":
    print(summary())
