import pandas as pd
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
app = FastAPI()
templates = Jinja2Templates(directory="templates")
#extract
file_path = "fee_data.xlsx"   

course_df = pd.read_excel(file_path, sheet_name="course_master")
funding_df = pd.read_excel(file_path, sheet_name="funding_rules")
regfee_df = pd.read_excel(file_path, sheet_name="registration_fee")
misc_df = pd.read_excel(file_path, sheet_name="misc_fee_rules")

#funding rules
def get_funding_rule(age, citizenship):
    for _, row in funding_df.iterrows():
        if (
            age >= row["min_age"]
            and age <= row["max_age"]
            and row["citizenship"] == citizenship
        ):
            return row
    return None

def get_registration_fee(course_id):
    row = regfee_df[regfee_df["course_id"] == course_id]

    if row.empty:
        return 0

    return float(row.iloc[0]["registration_fee"])

def get_misc_rule(course_id):
    row = misc_df[misc_df["course_id"] == course_id]

    if row.empty:
        row = misc_df[misc_df["course_id"] == "DEFAULT"]

    return row.iloc[0]

# calculation

def generate_proposal(course_id, age, citizenship):
    course = course_df[course_df["course_id"] == course_id].iloc[0]
    rule = get_funding_rule(age, citizenship)

    if rule is not None and rule["has_subsidy"] == True:
        if rule["funding_ratio"] == 0.5:
            payable = course["young_fee_remain"]
            subsidy_amount = course["young_subsidy"]
            credit = course["young_max_credit_psea"]
        elif rule["funding_ratio"] == 0.7:
            payable = course["old_fee_remain"]
            subsidy_amount = course["old_subsidy"]
            credit = course["old_max_credit_psea"]
        else:
            # unexpected funding ratio, treat as no subsidy
            payable = course["full_fee"] - course["grant_amount"]
            subsidy_amount = 0
            credit = 0
    else:
        # no subsidy
        payable = course["full_fee"] - course["grant_amount"]
        subsidy_amount = 0
        credit = 0  
    # Get Misc Fee Rule for the course, if not found, use default rule
    misc_rule = get_misc_rule(course_id)
    show_misc_total = misc_rule["rule_type"] == "special"
    textbook_display = misc_rule["textbook_display"]
    graduation_fee = misc_rule["graduation_fee"]
    net_payable = float(payable)

    two_installment = round(net_payable / 2)   # 2 payment over 6 months
    six_installment = round(net_payable / 6)   # monthly payment over 9 months

    registration_fee = get_registration_fee(course_id)
    textbooks_fee = 0.0  # temporary zero, depends on course
    registration_fee = get_registration_fee(course_id)

    if misc_rule["rule_type"] == "special":
        textbooks_fee = (70 * 4) + (20 * 1)
        misc_total = registration_fee + textbooks_fee
    else:
        textbooks_fee = 0.0
        misc_total = 0.0
    total_payable = misc_total
    result = {
        "course_name": course["course_name"],
        "age": age,
        "citizenship": citizenship,

        "full_fee": float(course["full_fee"]),
        "grant_amount": float(course["grant_amount"]),
        "subsidy_amount": float(subsidy_amount),
        "funding_applied": "YES" if (rule is not None and rule["has_subsidy"]) else "NO",

        "net_payable": net_payable,
        "two_installment": two_installment,
        "six_installment": six_installment,

        "registration_fee": registration_fee,
        "textbooks_fee": textbooks_fee,
        "textbook_display": textbook_display,
        "graduation_fee": graduation_fee,
        "misc_total": misc_total,
        "total": total_payable,
        "show_misc_total": show_misc_total,
        # optional (future use)
        "credit": float(credit),
    }
    return result

@app.get("/", response_class=HTMLResponse)
def form_page(request: Request):
    courses = course_df[["course_id", "course_name"]].to_dict("records")
    return templates.TemplateResponse("form.html", {
        "request": request,
        "courses": courses
    })

@app.post("/generate", response_class=HTMLResponse)
def generate(
    request: Request,
    course_id: str = Form(...),
    age: int = Form(...),
    citizenship: str = Form(...)
):
    result = generate_proposal(course_id, age, citizenship)

    courses = course_df[["course_id", "course_name"]].to_dict("records")

    return templates.TemplateResponse("form.html", {
        "request": request,
        "courses": courses,
        "result": result
    })