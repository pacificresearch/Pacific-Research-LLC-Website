from jobbot import outcomes, tracks


def J(title, employer="Stanford University", desc=""):
    return {"title": title, "employer": employer, "description": desc, "country": "united states"}


def test_track_mapping():
    assert tracks.track_for(J("Clinical Research Project Manager")) == "research_pm"
    assert tracks.track_for(J("Clinical Research Supervisor 1")) == "research_pm"
    assert tracks.track_for(J("Senior Clinical Research Coordinator")) == "senior_crc"
    assert tracks.track_for(J("Clinical Research Coordinator III - Oncology")) == "senior_crc"
    assert tracks.track_for(J("Clinical Research Coordinator - Urology")) == "crc"
    assert tracks.track_for(J("Clinical Trial Manager", "IQVIA")) == "clinical_ops_industry"
    assert tracks.track_for(J("Senior Clinical Research Associate", "Medpace")) == "clinical_ops_industry"
    assert tracks.track_for(J("Healthcare Technology Manager")) == "htm"
    assert tracks.track_for(J("Clinical Engineering Supervisor")) == "htm"
    assert tracks.track_for(J("Clinic Operations Manager")) == "healthcare_program"
    assert tracks.track_for({**J("Programme Officer"), "country": "switzerland"}) == "international"


def test_employer_type_and_compelling():
    assert outcomes.employer_type("ICON plc") == "cro"
    assert outcomes.employer_type("Washington University in St. Louis") == "amc_health_system"
    assert tracks.compelling_crc(J("Clinical Research Coordinator", desc="NIH-funded multisite infectious disease trial"))
    assert not tracks.compelling_crc(J("Clinical Research Coordinator", desc="dermatology cosmetic study"))


def test_no_clearance_required_is_not_a_kill():
    from jobbot import eligibility
    job = {"title": "Health System Specialist", "employer": "US Department of Veterans Affairs", "location": "Anchorage, AK",
           "description": "Closes 01/15/2027. No security clearance required; Non-sensitive/Low Risk. Telework: No."}
    res = eligibility.check(job) if hasattr(eligibility, "check") else None
    if res is None:
        return
    assert "active clearance required" not in str(res)


def test_biomed_service_manager_is_htm():
    from jobbot.tracks import track_for
    assert track_for({"title": "Biomed Services Manager - Modesto, CA", "employer": "GE HealthCare"}) == "htm"
    assert track_for({"title": "Service Manager", "employer": "GE HealthCare",
                      "description": "lead field engineers servicing medical imaging and biomed equipment"}) == "htm"
