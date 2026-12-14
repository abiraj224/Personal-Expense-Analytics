
from fastapi import FastAPI, Request, Form
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from fastapi.templating import Jinja2Templates

from datetime import date
from decimal import Decimal, InvalidOperation

from database import db


# --------------------------------------------------
# APP CONFIGURATION
# --------------------------------------------------

app = FastAPI(title="ExpenseTrack")

app.add_middleware(
    SessionMiddleware,
    secret_key="replace-this-with-a-long-random-secret-key"
)

app.mount(
    "/static",
    StaticFiles(directory="static"),
    name="static"
)

templates = Jinja2Templates(directory="templates")


# --------------------------------------------------
# CURRENT USER
# --------------------------------------------------

def get_current_user(request: Request):

    user_id = request.session.get("user_id")

    if not user_id:
        return None

    user = db.execute_query(
        """
        SELECT id, name, phone
        FROM users
        WHERE id = %s
        """,
        (user_id,),
        fetch="one"
    )

    return user


# --------------------------------------------------
# HOME
# --------------------------------------------------

@app.get("/")
async def home(request: Request):

    user = get_current_user(request)

    if user:
        return RedirectResponse(
            url="/dashboard",
            status_code=303
        )

    return RedirectResponse(
        url="/login",
        status_code=303
    )


# --------------------------------------------------
# LOGIN PAGE
# --------------------------------------------------

@app.get("/login")
async def login_page(request: Request):

    user = get_current_user(request)

    if user:
        return RedirectResponse(
            url="/dashboard",
            status_code=303
        )

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={}
    )


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

@app.post("/login")
async def login(
    request: Request,
    name: str = Form(...),
    phone: str = Form(...)
):

    try:

        user = db.execute_query(
            """
            SELECT id, name, phone
            FROM users
            WHERE name = %s AND phone = %s
            """,
            (name.strip(), phone.strip()),
            fetch="one"
        )

        if not user:

            return templates.TemplateResponse(
                request=request,
                name="login.html",
                context={
                    "error": "Invalid name or phone number."
                }
            )

        request.session["user_id"] = user["id"]

        return RedirectResponse(
            url="/dashboard",
            status_code=303
        )

    except Exception:

        raise


# --------------------------------------------------
# REGISTER
# --------------------------------------------------

@app.post("/register")
async def register(
    request: Request,
    name: str = Form(...),
    phone: str = Form(...)
):

    name = name.strip()
    phone = phone.strip()

    if len(name) < 2 or not phone.isdigit() or not (10 <= len(phone) <= 15):

        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "error": "Enter a valid name and phone number."
            }
        )

    try:

        existing_user = db.execute_query(
            """
            SELECT id
            FROM users
            WHERE phone = %s
            """,
            (phone,),
            fetch="one"
        )

        if existing_user:

            return templates.TemplateResponse(
                request=request,
                name="login.html",
                context={
                    "error": "This phone number is already registered. Please login."
                }
            )

        db.execute_query(
            """
            INSERT INTO users (name, phone)
            VALUES (%s, %s)
            """,
            (name, phone)
        )

        user = db.execute_query(
            """
            SELECT id, name, phone
            FROM users
            WHERE phone = %s
            """,
            (phone,),
            fetch="one"
        )

        if user:
            request.session["user_id"] = user["id"]

            return RedirectResponse(
                url="/dashboard",
                status_code=303
            )

        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "error": "Registration failed. Please try again."
            }
        )

    except Exception:

        raise


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

@app.get("/dashboard")
async def dashboard(request: Request):

    user = get_current_user(request)

    if not user:
        return RedirectResponse(
            url="/login",
            status_code=303
        )

    expenses = db.execute_query(
        """
        SELECT *
        FROM expenses
        WHERE user_id = %s
        ORDER BY expense_date DESC, id DESC
        """,
        (user["id"],),
        fetch="all"
    )

    category_totals = db.execute_query(
        """
        SELECT category, SUM(amount) AS total
        FROM expenses
        WHERE user_id = %s
        GROUP BY category
        ORDER BY total DESC
        """,
        (user["id"],),
        fetch="all"
    )

    total_expenses = sum(
        (row["amount"] for row in expenses),
        Decimal("0.00")
    )

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "user": user,
            "expenses": expenses,
            "total_expenses": total_expenses,
            "category_totals": category_totals
        }
    )


# --------------------------------------------------
# ADD EXPENSE PAGE
# --------------------------------------------------

@app.get("/add")
async def add_expense_page(request: Request):

    user = get_current_user(request)

    if not user:
        return RedirectResponse(
            url="/login",
            status_code=303
        )

    return templates.TemplateResponse(
        request=request,
        name="add_expense.html",
        context={
            "user": user
        }
    )


# --------------------------------------------------
# ADD EXPENSE
# --------------------------------------------------

@app.post("/add")
async def add_expense(
    request: Request,
    title: str = Form(...),
    amount: str = Form(...),
    category: str = Form(...),
    expense_date: str = Form(...),
    description: str = Form("")
):

    user = get_current_user(request)

    if not user:
        return RedirectResponse(
            url="/login",
            status_code=303
        )

    try:

        title = title.strip()
        category = category.strip()
        description = description.strip()

        expense_amount = Decimal(amount)

        parsed_date = date.fromisoformat(expense_date)

        if not title or not category:
            raise ValueError("Title and category are required.")

        if not expense_amount.is_finite() or expense_amount <= 0:
            raise ValueError("Enter a valid amount greater than zero.")

        db.execute_query(
            """
            INSERT INTO expenses
            (
                user_id,
                title,
                amount,
                category,
                expense_date,
                description
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                user["id"],
                title,
                expense_amount,
                category,
                parsed_date,
                description
            )
        )

        return RedirectResponse(
            url="/dashboard",
            status_code=303
        )

    except (ValueError, InvalidOperation):

        return templates.TemplateResponse(
            request=request,
            name="add_expense.html",
            context={
                "user": user,
                "error": "Please enter valid expense details."
            }
        )


# --------------------------------------------------
# EDIT EXPENSE PAGE
# --------------------------------------------------

@app.get("/edit/{expense_id}")
async def edit_expense_page(
    request: Request,
    expense_id: int
):

    user = get_current_user(request)

    if not user:
        return RedirectResponse(
            url="/login",
            status_code=303
        )

    expense = db.execute_query(
        """
        SELECT *
        FROM expenses
        WHERE id = %s AND user_id = %s
        """,
        (expense_id, user["id"]),
        fetch="one"
    )

    if not expense:
        return RedirectResponse(
            url="/dashboard",
            status_code=303
        )

    return templates.TemplateResponse(
        request=request,
        name="edit_expense.html",
        context={
            "user": user,
            "expense": expense
        }
    )


# --------------------------------------------------
# UPDATE EXPENSE
# --------------------------------------------------

@app.post("/edit/{expense_id}")
async def update_expense(
    request: Request,
    expense_id: int,
    title: str = Form(...),
    amount: str = Form(...),
    category: str = Form(...),
    expense_date: str = Form(...),
    description: str = Form("")
):

    user = get_current_user(request)

    if not user:
        return RedirectResponse(
            url="/login",
            status_code=303
        )

    expense = db.execute_query(
        """
        SELECT *
        FROM expenses
        WHERE id = %s AND user_id = %s
        """,
        (expense_id, user["id"]),
        fetch="one"
    )

    if not expense:
        return RedirectResponse(
            url="/dashboard",
            status_code=303
        )

    try:

        expense_amount = Decimal(amount)
        parsed_date = date.fromisoformat(expense_date)

        title = title.strip()
        category = category.strip()
        description = description.strip()

        if not title or not category:
            raise ValueError("Title and category are required.")

        if not expense_amount.is_finite() or expense_amount <= 0:
            raise ValueError("Invalid amount.")

        db.execute_query(
            """
            UPDATE expenses
            SET
                title = %s,
                amount = %s,
                category = %s,
                expense_date = %s,
                description = %s
            WHERE id = %s AND user_id = %s
            """,
            (
                title,
                expense_amount,
                category,
                parsed_date,
                description,
                expense_id,
                user["id"]
            )
        )

        return RedirectResponse(
            url="/dashboard",
            status_code=303
        )

    except (ValueError, InvalidOperation):

        expense["title"] = title
        expense["amount"] = amount
        expense["category"] = category
        expense["description"] = description

        return templates.TemplateResponse(
            request=request,
            name="edit_expense.html",
            context={
                "user": user,
                "expense": expense,
                "error": "Please enter valid expense details."
            }
        )


# --------------------------------------------------
# DELETE EXPENSE
# --------------------------------------------------

@app.post("/delete/{expense_id}")
async def delete_expense(
    request: Request,
    expense_id: int
):

    user = get_current_user(request)

    if not user:
        return RedirectResponse(
            url="/login",
            status_code=303
        )

    db.execute_query(
        """
        DELETE FROM expenses
        WHERE id = %s AND user_id = %s
        """,
        (expense_id, user["id"])
    )

    return RedirectResponse(
        url="/dashboard",
        status_code=303
    )


# --------------------------------------------------
# TRANSACTIONS
# --------------------------------------------------

@app.get("/transactions")
async def transactions_page(request: Request):

    user = get_current_user(request)

    if not user:
        return RedirectResponse(
            url="/login",
            status_code=303
        )

    expenses = db.execute_query(
        """
        SELECT *
        FROM expenses
        WHERE user_id = %s
        ORDER BY expense_date DESC, id DESC
        """,
        (user["id"],),
        fetch="all"
    )

    category_totals = db.execute_query(
        """
        SELECT category, SUM(amount) AS total
        FROM expenses
        WHERE user_id = %s
        GROUP BY category
        """,
        (user["id"],),
        fetch="all"
    )

    total_expenses = sum(
        (row["amount"] for row in expenses),
        Decimal("0.00")
    )

    return templates.TemplateResponse(
        request=request,
        name="transactions.html",
        context={
            "user": user,
            "expenses": expenses,
            "total_expenses": total_expenses,
            "category_totals": category_totals
        }
    )
# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

@app.get("/logout")
async def logout(request: Request):

    request.session.clear()

    return RedirectResponse(
        url="/login",
        status_code=303
    )
