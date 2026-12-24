import re

EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
WEBSITE_RE = re.compile(r"(?<![@\w.-])(?:(?:https?://|www\.)[A-Z0-9.-]+\.[A-Z]{2,}|(?:[A-Z0-9-]+\.)+(?:com|net|org|edu|eg|io)\b(?![\w.-]*@))(?:/\S*)?", re.IGNORECASE)
PHONE_RE = re.compile(
    r"(?<!\w)(?:\+\s?\d{1,3}[\s().-]?)?(?:\(?\d{2,4}\)?[\s().-]?)?\d{3,4}[\s.-]?\d{3,4}(?!\w)"
)

JOB_WORDS = (
    "manager", "director", "chief", "ceo", "cto", "cfo", "founder", "owner",
    "president", "engineer", "developer", "designer", "consultant", "accountant",
    "architect", "analyst", "specialist", "officer", "executive", "sales",
    "marketing", "assistant", "coordinator", "supervisor", "intern", "doctor",
    "professor", "agent", "realtor", "technician", "administrator",
    "مدير", "مديرة", "مهندس", "مهندسة", "دكتور", "دكتورة", "محاسب", "محاسبة",
    "مطور", "مصمم", "مصممة", "رئيس", "مؤسس", "مندوب", "استشاري", "محامي", "أخصائي",
)
ADDRESS_WORDS = (
    "street", "st.", "road", "rd.", "avenue", "ave.", "boulevard", "blvd",
    "city", "state", "zip", "postal", "suite", "apt", "apartment", "po box",
    "شارع", "ش.", "ميدان", "طريق", "مدينة", "برج", "عمارة", "الدور", "محافظة",
)


COMPANY_WORDS = (
    "solutions", "tech", "technologies", "company", "co", "ltd", "inc", "llc",
    "group", "agency", "studio", "trading", "شركة", "مؤسسة", "مجموعة",
)


def _looks_like_company(line):
    lowered = line.lower()
    return any(re.search(rf"(?<!\w){word}(?!\w)", lowered) for word in COMPANY_WORDS)


def _find_address(lines):
    for line in lines:
        lowered = line.lower()
        if "@" not in line and any(
            re.search(rf"(?<!\w){re.escape(word)}(?!\w)", lowered) for word in ADDRESS_WORDS
        ):
            line = re.sub(r"(?i)(city)\b.*$", r"\1", line).strip(" |,.;:")
            line = re.sub(r"^(?!po\b)[A-Za-z]{1,2}\s+(?=\d)", "", line, flags=re.IGNORECASE)
            return line
    return "Not found"


def _label_value(lines, labels):
    label_pattern = "|".join(labels)
    pattern = re.compile(rf"^\s*(?:{label_pattern})\s*[:\-]\s*(.+?)\s*$", re.IGNORECASE)
    for line in lines:
        match = pattern.search(line)
        if match:
            return match.group(1).strip()
    return "Not found"


def _first_match(pattern, text):
    match = pattern.search(text or "")
    return match.group(0).strip(" ,.;:") if match else "Not found"


def _clean_candidate_line(line, phone, email, website):
    candidate = line
    for value in (phone, email, website):
        if value and value != "Not found":
            candidate = candidate.replace(value, " ")
    candidate = re.sub(r"[^A-Za-z\u0621-\u065F&' .-]", " ", candidate)
    candidate = re.sub(r"\s+", " ", candidate).strip(" -&.,:;")
    return candidate


def _looks_like_job_title(line):
    lowered = line.lower().strip(" .,:;-")
    return any(re.search(rf"\b{re.escape(word)}\b", lowered) for word in JOB_WORDS)


def extract_information(raw_text):
    text = (raw_text or "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    text = re.sub("[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", text)
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    lines = [line for line in lines if line]

    email = _first_match(EMAIL_RE, text)
    phone = _first_match(PHONE_RE, text)
    website = _first_match(WEBSITE_RE, text)

    name = _label_value(lines, [r"full\s*name", r"name", "الاسم"])
    company = _label_value(lines, [r"company", r"organization", r"organisation", r"business", "الشركة", "شركة"])
    job_title = _label_value(lines, [r"job\s*title", r"title", r"position", r"role", "الوظيفة", "المسمى الوظيفي"])

    if job_title == "Not found":
        for line in lines:
            if _looks_like_job_title(line) and len(line) <= 55:
                job_title = line.strip(" .,:;-")
                break

    if name == "Not found":
        candidates = []
        for line in lines:
            candidate = _clean_candidate_line(line, phone, email, website)
            lowered = candidate.lower()
            if (2 <= len(candidate.split()) <= 4
                    and re.fullmatch(r"[A-Za-z\u0621-\u065F][A-Za-z\u0621-\u065F .'-]*", candidate)
                    and not _looks_like_job_title(candidate)
                    and not _looks_like_company(candidate)
                    and not any(term in lowered for term in ADDRESS_WORDS)):
                candidates.append(candidate)
        if candidates:
            user = email.split("@")[0].lower() if "@" in email else ""
            best = next(
                (c for c in candidates
                 if any(len(w) >= 3 and w.lower() in user for w in c.split())),
                candidates[0],
            )
            name = f"Possible: {best}"

    if company == "Not found":
        excluded = {name.replace("Possible: ", "").strip().lower(), job_title.lower()}
        for line in lines:
            candidate = _clean_candidate_line(line, phone, email, website)
            words = candidate.split()
            lowered = candidate.lower()
            if not candidate or lowered in excluded:
                continue
            if _looks_like_job_title(candidate):
                continue
            if any(term in lowered for term in ADDRESS_WORDS):
                continue
            if any(ch.isdigit() for ch in line):
                residue = re.sub(r"\d", "", line)
                if len(re.findall(r"[A-Za-z\u0621-\u065F]", residue)) < 3:
                    continue
            if 1 <= len(words) <= 4 and len(candidate) >= 3:
                if lowered not in {"email", "phone", "website", "fax", "tel", "mobile"}:
                    company = f"Possible: {candidate}"
                    break

    return {
        "Name": name,
        "Company": company,
        "Job Title": job_title,
        "Phone": phone,
        "Email": email,
        "Website": website,
        "Address": _find_address(lines),
    }
