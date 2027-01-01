import re

DURATION = r"(\d+)[\s-]*(month|year|yr)s?"


def extract_info(query):
    # shortcut: only finds a duration written before the word "policy", like "3-month-old insurance policy"
    policy = re.search(DURATION + r"[\s-]*(?:old\s+)?(?:[a-z]+\s+){0,2}policy", query, re.I)
    rest = query.replace(policy.group(0), "") if policy else query
    age = re.search(r"(\d+)[\s-]*(?:years?|yrs?)", rest, re.I)
    surgery = re.search(r"(?:(?:knee|hip|heart)\s+)?surgery", query, re.I)
    location = re.search(r"\b[Ii]n ([A-Z]\w+)", query)

    duration = None
    if policy:
        number = int(policy.group(1))
        unit = "month" if policy.group(2).lower() == "month" else "year"
        duration = f"{number} {unit}{'' if number == 1 else 's'}"

    return {
        "age": int(age.group(1)) if age else None,
        "procedure": surgery.group(0).lower() if surgery else None,
        "location": location.group(1) if location else None,
        "policy_duration": duration,
    }
