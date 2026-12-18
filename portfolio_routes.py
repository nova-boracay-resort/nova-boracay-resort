from flask import render_template
from app import app


@app.get("/portfolio")
def nova_digital_portfolio():
    """Public showcase page for the NOVA hospitality website project."""
    return render_template("portfolio.html")
