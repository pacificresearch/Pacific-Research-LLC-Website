"""Build B_sins.csv: GSA MAS Refresh 34 SIN list + eLibrary contractor counts +
published FY2024/FY2025 SIN sales (where available) + SIN-specific requirement
flags parsed from the Refresh 34 Large Category attachments + PRG scoring.

usage: python3 -I build.py <gsa_dir>
"""
import csv, json, math, re, sys, os

D = sys.argv[1]
r34 = list(csv.DictReader(open(os.path.join(D, 'sins_r34.csv'))))
blocks = json.load(open(os.path.join(D, 'raw/blocks.json')))
counts = {}
for line in open(os.path.join(D, 'raw/elib_counts.tsv')):
    s, c = line.rstrip('\n').split('\t')
    m = re.search(r'([\d,]+)', c)
    counts[s] = int(m.group(1).replace(',', '')) if m else None

FS = 'https://gsa.federalschedules.com/resources/gsa-mas-schedule-sales/'
GSS = 'https://www.gsascheduleservices.com/blog/professional-services-spending-breakdown/'
# FY2025 / FY2024 SIN sales. Source: FEDSched FY2025 analysis "sourced from GSA SSQ+"
# (secondary source; GSA's own SSQ+ export was not retrievable from this session).
# FY2024 = FY2025 - published increase, or the published FY2024 figure.
SALES = {
    '54151S':    (13145123776, 13145123776 - 261831997, FS),
    '541611':    (5958707029, 6560000000, FS + ' ; FY24 $6.56B (rounded) ' + GSS),
    '511210':    (5146276348, None, FS),
    '518210C':   (1832673441, 1832673441 - 293598551, FS),
    '541330ENG': (1454246737, None, FS),
    '561599L':   (1236709362, 1236709362 - 238164768, FS),
    '561210FAC': (1201448196, 1201448196 - 115406976, FS),
    '33411':     (1138915594, None, FS),
    '54151ECOM': (1137239259, None, FS),
    '54151':     (1012735728, 1012735728 - 168171277, FS),
    '561422':    (516615563, 516615563 - 244799068, FS),
    '611430ST':  (299478461, 299478461 - 160843084, FS),
    '541219':    (410363389, 410363389 - 137346721, FS),
    '54151HACS': (994630943, 994630943 - 81761102, FS),
    '4PL':       (522278120, 522278120 - 75065927, FS),
    '541519CSP': (23970572, 512441, FS),
    '334511T':   (7022849, 428029, FS),
    '532420LTOP': (8430184, 540314, FS),
    '518210FM':  (17840388, 1724729, FS),
    '541990':    (91796309, 19915356, FS),
}

# ---- requirement flags from the Refresh 34 category attachment block ----
FLAGS = [
    ('OEM certification/authorization', r'\bOEM\b|original equipment manufacturer|authorized (servic|dealer|reseller)|certified/authorized to perform'),
    ('State/local license or permit', r'(?<!software )\blicens(e|ed|ure)\b(?! (agreement|terms|key|fee|model))|\bpermits?\b'),
    ('Clearance mentioned (check if mandatory)', r'clearance|facility security|\bFCL\b'),
    ('Named certification/standard', r'(?-i:\b(FIPS|FedRAMP|ISO ?\d+|NAID|NIST|IDManagement|APL|UL ?\d+|NFPA|EPA|OSHA|NIOSH|HIPAA|HITECH|FISMA|CMMC|FAI|DAU|NARA|AAMI|DOT|FAA|ANSI|ASTM)\b)|Section 508'),
    ('Technical evaluation / extra narrative', r'oral|technical evaluation|scenario|narrative|demonstration|Technical Evaluation Board|must demonstrate'),
    ('Required template/attachment', r'template|price proposal template|\.xlsx|SOW|statement of work'),
    ('Insurance/bonding', r'(liability|general|workers|auto(mobile)?|professional) insurance|insurance (certificate|coverage|requirement)|\bbond(s|ing)?\b'),
    ('Personnel credentials', r'credential(ed|s)|licensed and credentialed|certified (personnel|instructor|staff)|professional certification'),
    ('Order/time limits', r'120 workdays|time limitation|maximum of \d+ workdays'),
]


def parse_block(s):
    t = re.sub(r'\s+', ' ', blocks.get(s, ''))
    out = {}
    m = re.search(r'Cooperative Purchasing:\s*(Yes|No)', t); out['coop'] = m.group(1) if m else ''
    m = re.search(r'Set Aside:\s*(Yes|No)', t); out['setaside'] = m.group(1) if m else ''
    m = re.search(r'Business Size\s+\S+\s+.*?(\$[\d.]+ million|[\d,]+ employees)', t); out['size'] = m.group(1) if m else ''
    i = t.find('Instructions:')
    out['instr'] = t[i + 13:i + 13 + 600].strip() if i >= 0 else ''
    flags = []
    for name, pat in FLAGS:
        if re.search(pat, t, re.I):
            flags.append(name)
    out['flags'] = flags
    return out


# ---- PRG classification (judgement; see B_sins.md for rationale) ----
# tier: A = credible now on key-personnel experience (Startup Springboard, still needs FASt Lane sponsor)
#       B = needs partner / hire / OEM or manufacturer authorization first
#       C = not feasible (license PRG cannot hold, capital/asset-heavy, regulated, scale)
#       X = add-on mechanism only (cannot stand alone)
# fit 0-5 = founder/key-personnel relevance; rec 0-10 = recurring-revenue character
M = {
 '541611':   ('A', 5, 6, 'Program/project mgmt + clinical research ops mgmt (Stanford, NIH/industry) + OAW medical ops mgmt as key-personnel references; later add Program Evaluation subgroup (RCT/impact-eval experience).'),
 '541990':   ('A', 5, 6, 'Scope lists public health planning, emergency preparedness/management, statistical services, performance & impact evaluation: direct match to NREMT/OAW/biostat-analytics background.'),
 '541690':   ('A', 4, 6, 'Technical consulting: research studies, program analysis, feasibility - clinical research and healthcare technology management (CBET, USAF 4A2X5).'),
 '611430':   ('A', 4, 5, 'Course development + instructor-led/web training (GCP/clinical research, HTM, PM). Must submit defined COTS course catalog with titles/lengths/syllabi.'),
 '611430ST': ('A', 3, 5, 'Emergency preparedness / first-responder training and COOP consulting (NREMT, TCCC/PHTLS, Level I trauma). Branded courses (AHA/NAEMT) need current instructor credentials - verify or hire.'),
 '54151HEAL':('A', 3, 7, 'Health analytics, clinical data systems (REDCap/OnCore/Medidata), biosurveillance/disease mgmt, telemedicine. IT category: HIPAA/HITECH/FISMA/NIST compliance; billed in arrears.'),
 '611710':   ('A', 3, 5, 'Educational support/training services; overlaps 611430 - lower volume, lower contractor count.'),
 '541614':   ('B', 3, 6, 'Deployment/contingency logistics - OAW evacuee ops + DOT shipping are adjacent; add a logistics key hire for credible references.'),
 '541990RISK':('B', 2, 6, 'PHI/PII risk & privacy assessments - GCP/HIPAA familiarity; needs privacy/security professional.'),
 '541910':   ('B', 2, 5, 'Survey design/analysis fits analytics (SAS/SPSS/R) but scope is marketing research; needs references in that domain.'),
 '541611W':  ('B', 2, 6, 'Workforce analytics - analytics skills fit, HR domain does not.'),
 '54161':    ('B', 2, 5, 'Agency human capital evaluation - evaluation skills fit, HR domain does not.'),
 '611430TD': ('B', 2, 5, 'Talent development training (HR category) - training fit, HR framing.'),
 '541715':   ('B', 2, 6, 'Covers life-science/medicine R&D but Refresh 34 limits it to research tied to an engineering solution and excludes FAR Part 35 R&D.'),
 '541330ENG':('B', 2, 6, 'Engineering services - CBET is technician-level; needs a degreed engineer key person. No A/E (Brooks Act) work.'),
 '541420':   ('B', 1, 6, 'Engineering system design/integration - needs engineer.'),
 '532490L':  ('B', 4, 8, 'Lab/biomedical equipment maintenance, calibration, warranties - founder CBET fit, but offeror must be OEM or OEM-approved/certified (certificate with offer).'),
 '532490ESA':('B', 4, 8, 'Equipment service agreements - same OEM certification rule as 532490L.'),
 '611430TTS':('B', 3, 5, 'Technical training on purchased equipment - OEM or OEM-approved required.'),
 '811310MR': ('B', 2, 8, 'Machinery maintenance - brand authorization letters requested.'),
 '811212':   ('B', 2, 8, 'IT equipment maintenance/repair parts - IT category, letter of supply rules for parts.'),
 '339113R':  ('B', 3, 3, 'Medical/rescue & patient-transport products (EMS fit) - manufacturer authorization (I-FSS-644), TAA, value-add via training/inservice.'),
 '339113LAB':('B', 3, 3, 'Lab equipment & products - manufacturer authorization, TAA.'),
 '334516':   ('B', 2, 3, 'Analytical instruments - manufacturer authorization, TAA.'),
 '334515':   ('B', 2, 3, 'Diagnostic/measuring/test equipment - manufacturer authorization, TAA.'),
 '333415':   ('B', 2, 3, 'Lab refrigerators/freezers (vaccine cold chain fit) - manufacturer authorization, TAA.'),
 '333314':   ('B', 2, 3, 'Microscopes - manufacturer authorization, TAA.'),
 '339113H':  ('B', 2, 3, 'Healthcare furniture - manufacturer authorization, TAA.'),
 '339113PA': ('B', 2, 4, 'Protective apparel/PPE - manufacturer authorization, TAA, Berry/nitrile carve-outs.'),
 '325612':   ('B', 2, 5, 'Disinfectants/sterilants - EPA-registered products, manufacturer authorization.'),
 '332216':   ('B', 2, 3, 'Rescue tools/equipment - manufacturer authorization, TAA.'),
 '339112':   ('B', 1, 3, 'Breathing air equipment - NIOSH approvals, manufacturer authorization.'),
 '624SS':    ('B', 3, 7, 'Veterans readjustment/behavioral health - requires licensed and credentialed clinicians; founder can be PM, not clinician.'),
 '561320':   ('B', 2, 9, 'Temporary staffing (aggregator, W2) - needs staffing-ops references; 120/240-workday limits; 15-30% margin.'),
 '561110':   ('B', 2, 8, 'Office administrative services - needs admin-services references.'),
 '56131':    ('B', 1, 6, 'Talent acquisition - recruiting references needed.'),
 '561920':   ('B', 1, 4, 'Event/conference planning - subcontractable; no founder references.'),
 '541930':   ('B', 1, 7, 'Translation/interpretation - linguist network + per-word pricing template; no founder language claims.'),
 '611630':   ('B', 1, 5, 'Linguistic training - needs language instructors.'),
 '518210DC': ('B', 1, 6, 'Document conversion - needs scanning partner.'),
 '493110RM': ('B', 1, 8, 'Physical records management - facility partner (NARA standards).'),
 '518210ERM':('B', 1, 8, 'Electronic records management - NARA ERM requirements spreadsheet.'),
 '54151S':   ('B', 2, 8, 'IT professional services - largest SIN; needs IT key personnel references beyond analytics.'),
 '611420':   ('B', 1, 5, 'IT training - needs IT instructors.'),
 '561210FAC':('B', 1, 10, 'Facilities maintenance - licensed local trade subs; complete FM offers need multi-service references.'),
 '561730':   ('B', 1, 9, 'Grounds maintenance - local subs.'),
 '541620':   ('B', 1, 6, 'Environmental consulting - needs environmental professional.'),
 '541219':   ('B', 1, 6, 'Budget/financial mgmt - needs financial-management key personnel.'),
 '541611LIT':('B', 1, 6, 'Litigation support - legal domain.'),
 '541611O':  ('B', 1, 5, 'Office mgmt needs assessment - narrow.'),
 '541612HC': ('B', 1, 6, 'HC strategy - HR domain.'),
 '561611':   ('B', 1, 7, 'Background investigations - investigator workforce, often clearance-dependent.'),
 '238910':   ('B', 1, 5, 'Installation/site prep - only with products/services on the contract.'),
 # Not feasible
 '561612':   ('C', 0, 9, 'Protective service (guards) - state PPO/guard-firm licenses (hard kill #3).'),
 '541110':   ('C', 0, 6, 'Legal services - law-firm licensure.'),
 '541211':   ('C', 0, 6, 'Auditing - CPA firm licensure/peer review.'),
 '562112':   ('C', 0, 7, 'Hazardous waste disposal - EPA/state permits, TSDF access.'),
 '562910REM':('C', 0, 6, 'Environmental remediation - construction-like, licensed, bonding.'),
 '562910RMI':('C', 0, 6, 'Environmental remediation multi-industry - as above.'),
 '561440':   ('C', 0, 6, 'Debt collection - state collection-agency licenses.'),
 '522310':   ('C', 0, 6, 'Loan servicing/asset mgmt - financial licensing.'),
 '531210':   ('C', 0, 5, 'Financial asset resolution - specialized.'),
 '541380':   ('C', 0, 6, 'Testing laboratory - accredited lab facility.'),
 '611512':   ('C', 0, 5, 'Flight training - FAA certificated school/aircraft.'),
 '481211O':  ('C', 0, 5, 'Air charter owner-operated - aircraft/Part 135.'),
 '481211B':  ('C', 0, 5, 'Air charter brokers - DOT Part 295 registration.'),
 '488190':   ('C', 0, 6, 'Aircraft maintenance - FAA repair station.'),
 '541715AIR':('C', 0, 5, 'Aircraft R&D - aerospace engineering.'),
 '541715APM':('C', 0, 5, 'Missile/space R&D - aerospace, likely clearances.'),
 '541330EMI':('C', 0, 6, 'Military/aerospace engineering - clearances, engineering firm.'),
 '541519PKI':('C', 0, 7, 'PKI shared service provider - FPKI certification.'),
 '541519CSP':('C', 0, 7, 'Credential service provider - identity assurance certification.'),
 '541519PIV':('C', 0, 6, 'HSPD-12 components - FIPS 201 APL.'),
 '334290PACS':('C', 0, 4, 'FIPS 201 PACS - APL-listed products.'),
 '541330SEC':('C', 0, 6, 'FICAM security integration - certified practitioner required.'),
 '518210FM': ('C', 0, 8, 'FM QSMO core financial systems - marketplace demo/evaluation.'),
 '518210GM': ('C', 0, 8, 'Grants QSMO marketplace - demo/evaluation.'),
 '54151HACS':('C', 0, 8, 'HACS - oral technical evaluation, cyber past performance.'),
 '561422':   ('C', 0, 9, 'Automated contact center - platform + scale.'),
 '517410':   ('C', 0, 8, 'COMSATCOM - satellite capacity.'),
 '517312':   ('C', 0, 8, 'Wireless carrier services.'),
 '561510':   ('C', 0, 8, 'Travel agent (TMC) services - SOW, IFF, scale.'),
 '561599L':  ('C', 0, 7, 'Lodging negotiations - scale/industry network.'),
 '531':      ('C', 0, 7, 'Employee relocation - FMR 102-118 audit standards, scale.'),
 '541511T':  ('C', 0, 7, 'Relocation software.'),
 '4PL':      ('C', 0, 8, 'Fourth-party logistics - enterprise scale.'),
 '541990L':  ('C', 0, 6, 'Law enforcement services - sworn/LE personnel.'),
 '561621H':  ('C', 0, 6, 'Harbor security - maritime security firm.'),
 '336992':   ('C', 0, 3, 'Armored vehicles - manufacturer.'),
 '336413':   ('C', 0, 3, 'Aircraft armoring - manufacturer.'),
 '333314NV': ('C', 0, 3, 'Night vision - export-controlled.'),
 '337215':   ('C', 0, 3, 'Firearm care - firearms-adjacent.'),
 '324110':   ('C', 0, 5, 'Propane - fuel distribution licensing.'),
 '336611':   ('C', 0, 5, 'Marine craft repair - shipyard.'),
 '532112':   ('C', 0, 6, 'Vehicle leasing fleet - capital.'),
 '532120':   ('C', 0, 6, 'Heavy vehicle leasing - capital.'),
 '511210':   ('C', 0, 8, 'Software licenses - pure license resale (PRG hard kill #1); IT letter of supply required.'),
 '54151ECOM':('C', 0, 8, 'E-commerce/subscription services - subscription resale (PRG hard kill #1).'),
 '54151':    ('C', 0, 8, 'Software maintenance - OEM maintenance resale (PRG hard kill #1 unless PRG performs the work).'),
 'OLM':      ('X', 0, 0, 'Order-level materials - attaches to services orders; not standalone.'),
 'ANCILLARY':('X', 0, 0, 'Ancillary supplies/services - only with a primary SIN.'),
 'ANCRA':    ('X', 0, 0, 'Ancillary repair & alterations - only with a primary SIN.'),
 'NEW':      ('X', 0, 0, 'Introduction of new items - only with a primary SIN.'),
 '541810ODC':('X', 0, 0, 'ODCs for marketing - only with marketing SINs.'),
}
VEHICLE_PREFIX = ('3361', '33611', '336211', '336212', '336612', '336991', '333924', '333923', '333921')


def demand_pts(sales, n):
    if sales:
        return min(25, max(2, round(25 * (math.log10(sales) - 6) / (math.log10(5e9) - 6)))), 'sales'
    if n is None:
        return 5, 'unknown'
    for lim, p in ((1000, 15), (300, 12), (100, 9), (30, 6), (0, 3)):
        if n >= lim:
            return p, 'proxy(contractor count)'


def growth_pts(g):
    if g is None:
        return 5
    return 10 if g > .20 else 8 if g > .05 else 6 if g >= 0 else 4 if g > -.10 else 2


def comp_pts(spc):
    if spc is None:
        return 7
    return 15 if spc > 5e6 else 12 if spc > 2e6 else 9 if spc > 1e6 else 6 if spc > 5e5 else 3


rows = []
for r in r34:
    s = r['SIN']
    p = parse_block(s)
    cc = r['Commodity Code']
    kind = {'C': 'Products', 'S': 'Services', 'B': 'Products+Services'}[cc]
    n = counts.get(s)
    fy25, fy24, src = SALES.get(s, (None, None, ''))
    g = (fy25 / fy24 - 1) if fy25 and fy24 else None
    spc = fy25 / n if fy25 and n else None
    if s in M:
        tier, fit, rec, note = M[s]
    elif s.startswith(VEHICLE_PREFIX) or r['Large Category Code'] == 'K' and cc == 'C':
        tier, fit, rec, note = 'C', 0, 3, 'Vehicle/marine/heavy equipment - dealer franchise or manufacturer; capital-heavy.'
    elif cc == 'C':
        tier, fit, rec, note = 'B', 1, 3, 'Product resale - needs manufacturer/distributor authorization (I-FSS-644; VPP or Letter of Supply), TAA-compliant sourcing.'
    else:
        tier, fit, rec, note = 'B', 1, 6 if cc == 'S' else 5, 'No founder references for this scope - needs a partner, key hire, or (for products) manufacturer authorization.'
    req = list(p['flags'])
    if cc in ('C', 'B'):
        req.append('TAA (all products)')
        if r['Large Category Code'] == 'F' or r['Subcategory Code'] == 'A10':
            req.append('Letter of Supply required with offer unless manufacturer in VPP')
        else:
            req.append('Supplier authorization per I-FSS-644 (CO may request, or GSA VPP data)')
    dp, dbasis = demand_pts(fy25, n)
    feas = fit * 6 if tier == 'A' else fit * 3 if tier == 'B' else 0
    wc = 10 if cc == 'S' else 7 if cc == 'B' else 4
    if tier == 'X':
        wc = 3
    score = dp + growth_pts(g) + comp_pts(spc) + feas + wc + rec if tier not in ('C', 'X') else 0
    rows.append({
        'sin': s,
        'large_category': r['Large Category'],
        'subcategory_code': r['Subcategory Code'],
        'subcategory': r['Subcategory'],
        'title': r['SIN Title'][len(s):].strip(' -'),
        'naics': r['List of NAICS'],
        'size_standard': p['size'],
        'products_services': kind,
        'psc': r['PSC Cd'],
        'cooperative_purchasing': r['State Local'],
        'max_order_limit_usd': r['Maximum Order Limit'],
        'contractors_elibrary_2026-12-01': n if n is not None else '',
        'fy2025_sales_usd': fy25 or '',
        'fy2024_sales_usd': fy24 or '',
        'yoy_growth_pct': round(g * 100, 1) if g is not None else '',
        'fy2025_sales_per_contractor_usd': round(spc) if spc else '',
        'sales_source': src or 'NOT RETRIEVED - SSQ+ export required (d2d.gsa.gov)',
        'startup_springboard': 'Available (no SIN-level exclusion in Refresh 34) - but only for FASt Lane offers with federal agency sponsorship / documented customer demand; non-IT FASt Lane = new offers only',
        'special_requirements': '; '.join(req),
        'sin_instructions_excerpt': p['instr'][:400],
        'prg_tier': {'A': 'A - credible now (key personnel)', 'B': 'B - partner/hire/authorization first', 'C': 'C - not feasible', 'X': 'X - add-on mechanism only'}[tier],
        'prg_rationale': note,
        'founder_fit_0_5': fit,
        'pts_demand_25': dp,
        'demand_basis': dbasis,
        'pts_growth_10': growth_pts(g),
        'pts_competition_15': comp_pts(spc),
        'pts_feasibility_30': feas,
        'pts_working_capital_10': wc,
        'pts_recurring_10': rec,
        'prg_score_100': score,
    })

rows.sort(key=lambda x: (-x['prg_score_100'], x['sin']))
for i, x in enumerate(rows, 1):
    x['rank_overall'] = i
out = os.path.join(D, 'B_sins.csv')
w = csv.DictWriter(open(out, 'w', newline=''), fieldnames=list(rows[0].keys()))
w.writeheader(); w.writerows(rows)
print('wrote', out, len(rows))
for t in 'ABCX':
    print(t, sum(1 for x in rows if x['prg_tier'].startswith(t)))
