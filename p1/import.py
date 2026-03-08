"""
AI Agent Project — Activity 1: Setup MongoDB + Import Sample Dataset
=====================================================================

This script does TWO things:
1. Generates a realistic sample dataset (a fictional company called "NovaTech")
2. Imports it into your local MongoDB

WHY THIS DATASET?
- 4 collections with different data types (strings, numbers, dates, arrays, nested objects)
- Relationships between collections (employees belong to departments, orders reference products)
- Enough variety that the LLM will need to pick the RIGHT tool and write DIFFERENT queries
- Small enough to understand, big enough to be interesting

COLLECTIONS:
- departments  (8 docs)   — company departments with budgets and headcount
- employees    (50 docs)  — people with salaries, skills, hire dates
- products     (30 docs)  — things the company sells with prices and stock
- orders       (100 docs) — customer orders referencing products

USAGE:
    pip install pymongo
    python setup_database.py

WHAT TO VERIFY AFTER RUNNING:
    Open MongoDB Compass or mongo shell and check:
    - Database "novatech" exists
    - 4 collections with the counts above
    - Run: db.employees.findOne() to see the document shape
"""

import random
import datetime
from pymongo import MongoClient

# =============================================================================
# CONFIGURATION — Change these if your MongoDB is different
# =============================================================================
MONGO_URI = "mongodb://localhost:27017"  # Default local MongoDB, no auth
DB_NAME = "novatech"                     # Our fictional company

# =============================================================================
# SEED for reproducibility — same data every time you run this
# =============================================================================
random.seed(42)

# =============================================================================
# DATA GENERATORS
# =============================================================================

def generate_departments():
    """
    8 departments. Each has a name, budget, location, and active status.
    These will be referenced by employees (employee.department matches department.name).
    """
    departments = [
        {
            "name": "Engineering",
            "budget": 2500000,
            "location": "Building A, Floor 3",
            "head": "Priya Sharma",
            "active": True,
            "established": datetime.datetime(2018, 1, 15)
        },
        {
            "name": "Marketing",
            "budget": 1200000,
            "location": "Building B, Floor 1",
            "head": "James Wilson",
            "active": True,
            "established": datetime.datetime(2018, 3, 1)
        },
        {
            "name": "Sales",
            "budget": 1800000,
            "location": "Building A, Floor 1",
            "head": "Maria Garcia",
            "active": True,
            "established": datetime.datetime(2018, 1, 15)
        },
        {
            "name": "Human Resources",
            "budget": 800000,
            "location": "Building B, Floor 2",
            "head": "David Chen",
            "active": True,
            "established": datetime.datetime(2018, 2, 1)
        },
        {
            "name": "Finance",
            "budget": 900000,
            "location": "Building A, Floor 2",
            "head": "Sarah Johnson",
            "active": True,
            "established": datetime.datetime(2018, 1, 15)
        },
        {
            "name": "Product",
            "budget": 1500000,
            "location": "Building A, Floor 3",
            "head": "Arun Patel",
            "active": True,
            "established": datetime.datetime(2019, 6, 1)
        },
        {
            "name": "Customer Support",
            "budget": 600000,
            "location": "Building C, Floor 1",
            "head": "Lisa Thompson",
            "active": True,
            "established": datetime.datetime(2019, 1, 10)
        },
        {
            "name": "Research",
            "budget": 2000000,
            "location": "Building D, Floor 1",
            "head": "Kenji Tanaka",
            "active": False,  # Merged into Engineering — gives us a filter scenario
            "established": datetime.datetime(2020, 3, 15)
        },
    ]
    return departments


def generate_employees(departments):
    """
    50 employees across departments. Each has:
    - name, email, department, salary, hire_date
    - skills (array of strings — good for $in queries)
    - performance_rating (1-5 — good for range queries)
    - is_remote (boolean — good for filter queries)
    """
    first_names = [
        "Aashish", "Priya", "James", "Maria", "David", "Sarah", "Arun", "Lisa",
        "Kenji", "Emma", "Raj", "Sofia", "Carlos", "Yuki", "Ahmed", "Anna",
        "Wei", "Fatima", "Oliver", "Zara", "Ravi", "Nina", "Hassan", "Elena",
        "Takeshi", "Anya", "Miguel", "Chen", "Amara", "Viktor", "Deepa", "Lucas",
        "Mei", "Ibrahim", "Sasha", "Arjun", "Clara", "Omar", "Hana", "Felix",
        "Kavya", "Diego", "Yuna", "Nikolai", "Leila", "Sanjay", "Iris", "Tariq",
        "Mika", "Rafael"
    ]
    last_names = [
        "Kumar", "Sharma", "Wilson", "Garcia", "Chen", "Johnson", "Patel", "Thompson",
        "Tanaka", "Brown", "Gupta", "Martinez", "Lopez", "Sato", "Ali", "Kowalski",
        "Zhang", "Hassan", "Smith", "Khan", "Iyer", "Petrov", "Fernandez", "Kim",
        "Nakamura", "Volkov", "Santos", "Li", "Diallo", "Johansson", "Reddy", "Anderson",
        "Wang", "Okafor", "Novak", "Rao", "Weber", "Said", "Park", "Mueller",
        "Nair", "Rivera", "Yamamoto", "Kozlov", "Moreau", "Desai", "Van der Berg", "Aydin",
        "Suzuki", "Costa"
    ]

    all_skills = [
        "Python", "JavaScript", "TypeScript", "React", "Node.js", "MongoDB",
        "PostgreSQL", "AWS", "Docker", "Kubernetes", "Machine Learning",
        "Data Analysis", "Excel", "Tableau", "Figma", "Communication",
        "Project Management", "Agile", "Sales Strategy", "Negotiation",
        "Customer Service", "Technical Writing", "Go", "Rust", "Java",
        "SQL", "Power BI", "Leadership", "Public Speaking", "SEO"
    ]

    # Weight departments so Engineering and Sales have more people
    dept_names = [d["name"] for d in departments if d["active"]]
    dept_weights = {
        "Engineering": 15, "Sales": 10, "Marketing": 6,
        "Product": 6, "Finance": 4, "Human Resources": 4,
        "Customer Support": 5
    }

    employees = []
    used_emails = set()

    for i in range(50):
        first = first_names[i]
        last = last_names[i]

        # Pick department based on weights
        dept = random.choices(
            dept_names,
            weights=[dept_weights[d] for d in dept_names],
            k=1
        )[0]

        # Generate unique email
        email = f"{first.lower()}.{last.lower()}@novatech.com"
        if email in used_emails:
            email = f"{first.lower()}.{last.lower()}{i}@novatech.com"
        used_emails.add(email)

        # Salary based on department
        salary_ranges = {
            "Engineering": (75000, 150000),
            "Sales": (55000, 120000),
            "Marketing": (50000, 100000),
            "Product": (70000, 140000),
            "Finance": (60000, 120000),
            "Human Resources": (50000, 90000),
            "Customer Support": (40000, 70000),
        }
        low, high = salary_ranges[dept]
        salary = round(random.randint(low, high), -3)  # Round to nearest 1000

        # Random hire date between 2019 and 2024
        start = datetime.datetime(2019, 1, 1)
        end = datetime.datetime(2024, 12, 31)
        days_between = (end - start).days
        hire_date = start + datetime.timedelta(days=random.randint(0, days_between))

        # Pick 2-5 random skills
        num_skills = random.randint(2, 5)
        skills = random.sample(all_skills, num_skills)

        employee = {
            "name": f"{first} {last}",
            "email": email,
            "department": dept,
            "salary": salary,
            "hire_date": hire_date,
            "skills": skills,
            "performance_rating": round(random.uniform(1.0, 5.0), 1),
            "is_remote": random.choice([True, False]),
        }
        employees.append(employee)

    return employees


def generate_products():
    """
    30 products the company sells. Each has:
    - name, category, price, stock_quantity
    - tags (array — good for array queries)
    - rating (float — good for sorting/filtering)
    - created_at (date)
    """
    categories = ["Software", "Hardware", "Services", "Accessories"]

    products_data = [
        ("NovaTech Pro Suite", "Software", 299.99, ["enterprise", "productivity", "cloud"]),
        ("NovaTech Lite", "Software", 49.99, ["starter", "productivity"]),
        ("CloudSync Platform", "Software", 199.99, ["cloud", "sync", "enterprise"]),
        ("DataVault Backup", "Software", 149.99, ["backup", "security", "cloud"]),
        ("AI Analytics Engine", "Software", 499.99, ["ai", "analytics", "enterprise"]),
        ("DevOps Toolkit", "Software", 179.99, ["devops", "automation", "ci-cd"]),
        ("SecureShield Antivirus", "Software", 79.99, ["security", "antivirus"]),
        ("CodeCollab IDE", "Software", 129.99, ["development", "collaboration"]),
        ("SmartDash Dashboard", "Software", 89.99, ["analytics", "dashboard", "visualization"]),
        ("APIGateway Pro", "Software", 349.99, ["api", "enterprise", "integration"]),
        ("NovaPad Tablet", "Hardware", 599.99, ["tablet", "portable", "touchscreen"]),
        ("NovaBook Laptop 14", "Hardware", 1299.99, ["laptop", "portable", "professional"]),
        ("NovaBook Laptop 16", "Hardware", 1799.99, ["laptop", "portable", "high-performance"]),
        ("NovaDesk Monitor 27", "Hardware", 449.99, ["monitor", "display", "4k"]),
        ("NovaDesk Monitor 32", "Hardware", 699.99, ["monitor", "display", "ultrawide"]),
        ("NovaDock Station", "Hardware", 249.99, ["dock", "connectivity", "usb-c"]),
        ("NovaKey Keyboard", "Hardware", 149.99, ["keyboard", "mechanical", "wireless"]),
        ("NovaMouse Pro", "Hardware", 89.99, ["mouse", "ergonomic", "wireless"]),
        ("NovaHub USB-C", "Hardware", 69.99, ["hub", "usb-c", "portable"]),
        ("NovaCam Webcam 4K", "Hardware", 179.99, ["webcam", "4k", "streaming"]),
        ("Setup & Migration Service", "Services", 999.99, ["setup", "migration", "onboarding"]),
        ("Premium Support Plan", "Services", 2499.99, ["support", "enterprise", "24-7"]),
        ("Training Workshop", "Services", 499.99, ["training", "workshop", "education"]),
        ("Security Audit", "Services", 1499.99, ["security", "audit", "compliance"]),
        ("Custom Integration", "Services", 3999.99, ["custom", "integration", "enterprise"]),
        ("Laptop Sleeve 14", "Accessories", 39.99, ["sleeve", "protection", "portable"]),
        ("Laptop Sleeve 16", "Accessories", 44.99, ["sleeve", "protection", "portable"]),
        ("USB-C Cable Pack", "Accessories", 24.99, ["cable", "usb-c", "charging"]),
        ("Screen Protector", "Accessories", 19.99, ["protection", "screen", "anti-glare"]),
        ("Ergonomic Wrist Rest", "Accessories", 34.99, ["ergonomic", "comfort", "desk"]),
    ]

    products = []
    for name, category, price, tags in products_data:
        stock = random.randint(0, 500) if category != "Services" else None
        created = datetime.datetime(2023, 1, 1) + datetime.timedelta(days=random.randint(0, 730))

        product = {
            "name": name,
            "category": category,
            "price": price,
            "stock_quantity": stock,
            "tags": tags,
            "rating": round(random.uniform(3.0, 5.0), 1),
            "created_at": created,
            "is_available": True if stock is None or stock > 0 else False,
        }
        products.append(product)

    return products


def generate_orders(employees, products):
    """
    100 orders. Each has:
    - customer_name, customer_email (external customers, not employees)
    - items (array of {product_name, quantity, unit_price})
    - total_amount (computed)
    - status (pending/shipped/delivered/cancelled)
    - order_date
    - sales_rep (references an employee name from Sales department)
    """
    customer_first = [
        "Alex", "Jordan", "Morgan", "Casey", "Riley", "Taylor", "Quinn", "Avery",
        "Peyton", "Skyler", "Dakota", "Reese", "Cameron", "Kendall", "Blake",
        "Harper", "Sawyer", "Rowan", "Parker", "Logan", "Emery", "Finley",
        "Jesse", "Sam", "Drew", "Bailey", "Charlie", "Pat", "Robin", "Jamie"
    ]
    customer_last = [
        "Anderson", "Baker", "Clark", "Davis", "Evans", "Foster", "Green", "Hall",
        "Irving", "Jones", "King", "Lee", "Miller", "Nash", "Owen", "Price",
        "Quinn", "Ross", "Stone", "Turner", "Upton", "Vance", "Ward", "Young",
        "Zimmerman", "Brooks", "Cooper", "Dixon", "Ellis", "Ford"
    ]

    statuses = ["pending", "shipped", "delivered", "delivered", "delivered", "cancelled"]
    # More delivered than anything else — realistic distribution

    sales_reps = [e["name"] for e in employees if e["department"] == "Sales"]
    # Available products (not services for simplicity)
    buyable = [p for p in products if p["category"] != "Services"]

    orders = []
    for i in range(100):
        first = random.choice(customer_first)
        last = random.choice(customer_last)

        # Pick 1-4 products per order
        num_items = random.randint(1, 4)
        chosen_products = random.sample(buyable, min(num_items, len(buyable)))

        items = []
        total = 0
        for p in chosen_products:
            qty = random.randint(1, 5)
            items.append({
                "product_name": p["name"],
                "quantity": qty,
                "unit_price": p["price"]
            })
            total += qty * p["price"]

        order_date = datetime.datetime(2024, 1, 1) + datetime.timedelta(
            days=random.randint(0, 430)  # Orders from Jan 2024 to Mar 2025
        )

        order = {
            "order_id": f"ORD-{1000 + i}",
            "customer_name": f"{first} {last}",
            "customer_email": f"{first.lower()}.{last.lower()}@email.com",
            "items": items,
            "total_amount": round(total, 2),
            "status": random.choice(statuses),
            "order_date": order_date,
            "sales_rep": random.choice(sales_reps) if sales_reps else "Unassigned",
            "payment_method": random.choice(["credit_card", "debit_card", "bank_transfer", "paypal"]),
        }
        orders.append(order)

    return orders


# =============================================================================
# MAIN — Import into MongoDB
# =============================================================================

def main():
    print("=" * 60)
    print("NovaTech Database Setup")
    print("=" * 60)

    # Step 1: Connect to MongoDB
    print(f"\n[1/5] Connecting to MongoDB at {MONGO_URI}...")
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        # Force a connection to verify it works
        client.server_info()
        print("      Connected successfully!")
    except Exception as e:
        print(f"      ERROR: Could not connect to MongoDB!")
        print(f"      Make sure MongoDB is running on {MONGO_URI}")
        print(f"      Error details: {e}")
        return

    # Step 2: Drop existing database (clean slate)
    print(f"\n[2/5] Dropping existing '{DB_NAME}' database (if any)...")
    client.drop_database(DB_NAME)
    db = client[DB_NAME]
    print("      Done.")

    # Step 3: Generate data
    print("\n[3/5] Generating sample data...")
    departments = generate_departments()
    employees = generate_employees(departments)
    products = generate_products()
    orders = generate_orders(employees, products)
    print(f"      Generated: {len(departments)} departments, {len(employees)} employees, "
          f"{len(products)} products, {len(orders)} orders")

    # Step 4: Insert into MongoDB
    print("\n[4/5] Inserting data into MongoDB...")

    db.departments.insert_many(departments)
    print(f"      ✓ departments: {len(departments)} documents")

    db.employees.insert_many(employees)
    print(f"      ✓ employees:   {len(employees)} documents")

    db.products.insert_many(products)
    print(f"      ✓ products:    {len(products)} documents")

    db.orders.insert_many(orders)
    print(f"      ✓ orders:      {len(orders)} documents")

    # Step 5: Verify
    print("\n[5/5] Verifying...")
    collections = db.list_collection_names()
    print(f"      Database: {DB_NAME}")
    print(f"      Collections: {', '.join(sorted(collections))}")
    for coll_name in sorted(collections):
        count = db[coll_name].count_documents({})
        sample = db[coll_name].find_one({}, {"_id": 0})
        print(f"\n      {coll_name} ({count} docs)")
        print(f"      Fields: {', '.join(sample.keys())}")

    print("\n" + "=" * 60)
    print("Setup complete! Your database is ready.")
    print(f"Database: {DB_NAME}")
    print(f"Connection: {MONGO_URI}")
    print("=" * 60)
    print("\nTry these in mongo shell or Compass:")
    print(f'  use {DB_NAME}')
    print(f'  db.employees.find({{department: "Engineering"}})')
    print(f'  db.products.find({{category: "Software"}})')
    print(f'  db.orders.find({{status: "delivered"}}).count()')
    print(f'  db.departments.find({{active: true}})')

    client.close()


if __name__ == "__main__":
    main()