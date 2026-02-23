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
  
    net_payable = float(payable)

    two_installment = round(net_payable / 2)   # 2 payment over 6 months
    six_installment = round(net_payable / 6)   # monthly payment over 9 months

    registration_fee = get_registration_fee(course_id)
    textbooks_fee = None    # temporary zero, depends on course
    misc_total = None       # temporary zero, depends on course and other factors
    total_payable = (misc_total if misc_total is not None else 0) + (textbooks_fee if textbooks_fee is not None else 0) + registration_fee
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
        "misc_total": misc_total,
        "total": total_payable,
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