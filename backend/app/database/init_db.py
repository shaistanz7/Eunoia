"""
Database initialization module.
Creates the e-commerce SQLite database with schema and sample data.
"""

import os
from datetime import datetime, timedelta
import random
from sqlalchemy import (
    create_engine, Column, Integer, String, Float,
    DateTime, ForeignKey, Text, inspect
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

# ── ORM Base ──────────────────────────────────────────────────────────────────
Base = declarative_base()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./ecommerce.db")


# ── Models ────────────────────────────────────────────────────────────────────

class Customer(Base):
    __tablename__ = "customers"

    customer_id  = Column(Integer, primary_key=True, index=True)
    first_name   = Column(String(50), nullable=False)
    last_name    = Column(String(50), nullable=False)
    email        = Column(String(120), unique=True, nullable=False)
    city         = Column(String(80))
    state        = Column(String(80))
    country      = Column(String(80), default="USA")
    created_at   = Column(DateTime, default=datetime.utcnow)

    orders       = relationship("Order", back_populates="customer")


class Product(Base):
    __tablename__ = "products"

    product_id     = Column(Integer, primary_key=True, index=True)
    product_name   = Column(String(200), nullable=False)
    category       = Column(String(100))
    price          = Column(Float, nullable=False)
    cost           = Column(Float)
    stock_quantity = Column(Integer, default=0)
    created_at     = Column(DateTime, default=datetime.utcnow)

    order_items    = relationship("OrderItem", back_populates="product")
    inventory      = relationship("Inventory", back_populates="product", uselist=False)


class Order(Base):
    __tablename__ = "orders"

    order_id         = Column(Integer, primary_key=True, index=True)
    customer_id      = Column(Integer, ForeignKey("customers.customer_id"))
    order_date       = Column(DateTime, default=datetime.utcnow)
    total_amount     = Column(Float)
    status           = Column(String(50), default="pending")
    shipping_address = Column(Text)

    customer    = relationship("Customer", back_populates="orders")
    order_items = relationship("OrderItem", back_populates="order")


class OrderItem(Base):
    __tablename__ = "order_items"

    order_item_id = Column(Integer, primary_key=True, index=True)
    order_id      = Column(Integer, ForeignKey("orders.order_id"))
    product_id    = Column(Integer, ForeignKey("products.product_id"))
    quantity      = Column(Integer, nullable=False)
    price         = Column(Float, nullable=False)

    order   = relationship("Order", back_populates="order_items")
    product = relationship("Product", back_populates="order_items")


class Inventory(Base):
    __tablename__ = "inventory"

    inventory_id = Column(Integer, primary_key=True, index=True)
    product_id   = Column(Integer, ForeignKey("products.product_id"), unique=True)
    quantity     = Column(Integer, default=0)
    last_updated = Column(DateTime, default=datetime.utcnow)

    product = relationship("Product", back_populates="inventory")


# ── Sample Data ───────────────────────────────────────────────────────────────

CUSTOMERS = [
    ("Alice", "Johnson",  "alice@example.com",    "New York",    "NY"),
    ("Bob",   "Smith",    "bob@example.com",       "Los Angeles", "CA"),
    ("Carol", "Williams", "carol@example.com",     "Chicago",     "IL"),
    ("David", "Brown",    "david@example.com",     "Houston",     "TX"),
    ("Eva",   "Davis",    "eva@example.com",       "Phoenix",     "AZ"),
    ("Frank", "Miller",   "frank@example.com",     "Philadelphia","PA"),
    ("Grace", "Wilson",   "grace@example.com",     "San Antonio", "TX"),
    ("Hank",  "Moore",    "hank@example.com",      "San Diego",   "CA"),
    ("Iris",  "Taylor",   "iris@example.com",      "Dallas",      "TX"),
    ("Jack",  "Anderson", "jack@example.com",      "San Jose",    "CA"),
    ("Karen", "Thomas",   "karen@example.com",     "Austin",      "TX"),
    ("Leo",   "Jackson",  "leo@example.com",       "Jacksonville","FL"),
    ("Mia",   "White",    "mia@example.com",       "Fort Worth",  "TX"),
    ("Noah",  "Harris",   "noah@example.com",      "Columbus",    "OH"),
    ("Olivia","Martin",   "olivia@example.com",    "Charlotte",   "NC"),
]

PRODUCTS = [
    # Electronics
    ("Laptop Pro 15",       "Electronics", 1299.99, 850.00,  45),
    ("Wireless Mouse",      "Electronics",   29.99,  12.00, 200),
    ("USB-C Hub 7-Port",    "Electronics",   49.99,  22.00, 150),
    ("Noise-Cancel Headphones","Electronics",199.99, 95.00,  80),
    ("Mechanical Keyboard", "Electronics",  129.99,  60.00, 120),
    ("4K Monitor 27in",     "Electronics",  499.99, 280.00,  35),
    ("Webcam 1080p",        "Electronics",   79.99,  35.00, 110),
    # Clothing
    ("Running Sneakers",    "Clothing",      89.99,  30.00, 300),
    ("Denim Jeans",         "Clothing",      59.99,  18.00, 250),
    ("Polo Shirt",          "Clothing",      34.99,  10.00, 400),
    ("Winter Jacket",       "Clothing",     149.99,  55.00, 180),
    ("Sports Shorts",       "Clothing",      24.99,   8.00, 350),
    # Home & Garden
    ("Coffee Maker Deluxe", "Home & Garden", 99.99,  45.00,  90),
    ("Blender Pro",         "Home & Garden", 69.99,  28.00, 130),
    ("Air Purifier",        "Home & Garden",189.99,  80.00,  60),
    ("Smart Thermostat",    "Home & Garden",149.99,  65.00,  75),
    # Books
    ("Python Programming",  "Books",         39.99,  12.00, 500),
    ("Data Science Guide",  "Books",         44.99,  14.00, 420),
    ("Machine Learning 101","Books",          34.99,  11.00, 380),
    ("Web Dev Handbook",    "Books",          29.99,  10.00, 450),
]

STATUSES = ["delivered", "shipped", "processing", "pending", "cancelled"]


def generate_sample_data(session):
    """Insert realistic sample data into the database."""
    random.seed(42)
    base_date = datetime(2024, 1, 1)

    # ── Customers ──────────────────────────────────────────────────────────
    customers = []
    for i, (fn, ln, em, city, state) in enumerate(CUSTOMERS):
        c = Customer(
            first_name=fn, last_name=ln, email=em,
            city=city, state=state, country="USA",
            created_at=base_date + timedelta(days=random.randint(0, 60))
        )
        session.add(c)
        customers.append(c)

    session.flush()

    # ── Products ───────────────────────────────────────────────────────────
    products = []
    for pname, cat, price, cost, stock in PRODUCTS:
        p = Product(
            product_name=pname, category=cat,
            price=price, cost=cost,
            stock_quantity=stock,
            created_at=base_date + timedelta(days=random.randint(0, 30))
        )
        session.add(p)
        products.append(p)

    session.flush()

    # ── Inventory ──────────────────────────────────────────────────────────
    for p in products:
        inv = Inventory(
            product_id=p.product_id,
            quantity=p.stock_quantity,
            last_updated=datetime.utcnow()
        )
        session.add(inv)

    # ── Orders + OrderItems ────────────────────────────────────────────────
    for i in range(60):
        customer = random.choice(customers)
        order_date = base_date + timedelta(days=random.randint(0, 180))
        status = random.choices(
            STATUSES, weights=[50, 20, 15, 10, 5], k=1
        )[0]
        num_items = random.randint(1, 4)
        chosen_products = random.sample(products, min(num_items, len(products)))

        order = Order(
            customer_id=customer.customer_id,
            order_date=order_date,
            status=status,
            shipping_address=f"{random.randint(100,999)} Main St, {customer.city}, {customer.state}",
        )
        session.add(order)
        session.flush()

        total = 0.0
        for prod in chosen_products:
            qty = random.randint(1, 3)
            item_price = prod.price
            total += qty * item_price
            oi = OrderItem(
                order_id=order.order_id,
                product_id=prod.product_id,
                quantity=qty,
                price=item_price
            )
            session.add(oi)

        order.total_amount = round(total, 2)

    session.commit()


def init_db():
    """Initialize the database — create tables and seed sample data."""
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
    )

    # Check if already initialized
    inspector = inspect(engine)
    tables_exist = inspector.has_table("customers")

    Base.metadata.create_all(bind=engine)

    if not tables_exist:
        Session = sessionmaker(bind=engine)
        session = Session()
        try:
            generate_sample_data(session)
            print("Database initialized with sample data.")
        except Exception as e:
            session.rollback()
            print(f"Error seeding database: {e}")
            raise
        finally:
            session.close()
    else:
        print("Database already initialized, skipping seed.")

    return engine


def get_engine():
    return create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
    )


def get_session():
    engine = get_engine()
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()
