
from fastapi import FastAPI, Request, Form
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from database import get_connection
from abc import ABC, abstractmethod

app = FastAPI()

templates = Jinja2Templates(directory="templates")

app.mount("/static", StaticFiles(directory="static"), name="static")


# OOPS: Class and Object
class ExpenseDetails:

    def __init__(self, title, amount, category, expense_date, description):
        self.title = title
        self.__amount = amount
        self.category = category
        self.expense_date = expense_date
        self.description = description

    # Encapsulation
    def get_amount(self):
        return self.__amount


# OOPS: Abstraction
class ExpenseOperations(ABC):

    @abstractmethod
    def calculate_total(self):
        pass


# OOPS: Inheritance
class ExpenseManager(ExpenseOperations):

    def calculate_total(self):
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("SELECT SUM(amount) FROM expenses")
        result = cursor.fetchone()

        cursor.close()
        connection.close()

        return float(result[0] or 0)


# OOPS: Polymorphism
class CategoryExpense(ExpenseOperations):

    def calculate_total(self):
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT category, SUM(amount)
            FROM expenses
            GROUP BY category
        """)

        result = cursor.fetchall()

        cursor.close()
        connection.close()

        return result


# Dashboard
@app.get("/")
def home(request: Request):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT * FROM expenses ORDER BY expense_date DESC")
    expenses = cursor.fetchall()

    cursor.execute("SELECT COUNT(*) AS count FROM expenses")
    count = cursor.fetchone()["count"]

    cursor.execute("SELECT COUNT(DISTINCT category) AS count FROM expenses")
    categories = cursor.fetchone()["count"]

    cursor.close()
    connection.close()

    total = ExpenseManager().calculate_total()
    category_data = CategoryExpense().calculate_total()

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "expenses": expenses,
            "total": total,
            "count": count,
            "categories": categories,
            "category_data": category_data
        }
    )


# Add Expense Page
@app.get("/add")
def add_page(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="add_expense.html",
        context={}
    )


# Save Expense
@app.post("/add")
def add_expense(
    title: str = Form(...),
    amount: float = Form(...),
    category: str = Form(...),
    expense_date: str = Form(...),
    description: str = Form("")
):

    expense = ExpenseDetails(
        title, amount, category, expense_date, description
    )

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO expenses
        (title, amount, category, expense_date, description)
        VALUES (%s, %s, %s, %s, %s)
    """, (
        expense.title,
        expense.get_amount(),
        expense.category,
        expense.expense_date,
        expense.description
    ))

    connection.commit()
    cursor.close()
    connection.close()

    return RedirectResponse("/", status_code=303)


# Edit Expense Page
@app.get("/edit/{expense_id}")
def edit_page(request: Request, expense_id: int):

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM expenses WHERE id=%s",
        (expense_id,)
    )

    expense = cursor.fetchone()

    cursor.close()
    connection.close()

    if expense is None:
        return RedirectResponse("/", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="edit_expense.html",
        context={"expense": expense}
    )


# Update Expense
@app.post("/edit/{expense_id}")
def update_expense(
    expense_id: int,
    title: str = Form(...),
    amount: float = Form(...),
    category: str = Form(...),
    expense_date: str = Form(...),
    description: str = Form("")
):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE expenses
        SET title=%s, amount=%s, category=%s,
            expense_date=%s, description=%s
        WHERE id=%s
    """, (
        title, amount, category,
        expense_date, description, expense_id
    ))

    connection.commit()
    cursor.close()
    connection.close()

    return RedirectResponse("/", status_code=303)


# Delete Expense
@app.get("/delete/{expense_id}")
def delete_expense(expense_id: int):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "DELETE FROM expenses WHERE id=%s",
        (expense_id,)
    )

    connection.commit()
    cursor.close()
    connection.close()

    return RedirectResponse("/", status_code=303)
