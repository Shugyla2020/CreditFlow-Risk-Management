"""Relational domain model. Production profile PostgreSQL; SQLite only for local demo/tests."""
import os
from datetime import datetime, timezone
from sqlalchemy import (create_engine, String, Integer, Float, Text, ForeignKey, DateTime, Boolean, CheckConstraint, UniqueConstraint, JSON)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy import event
DB_URL=os.getenv("DATABASE_URL","sqlite:///./creditflow.db")
engine=create_engine(DB_URL,connect_args={"check_same_thread":False} if DB_URL.startswith("sqlite") else {},pool_pre_ping=True)
if DB_URL.startswith("sqlite"):
    @event.listens_for(engine,"connect")
    def _fk(conn, _): conn.execute("PRAGMA foreign_keys=ON")
Session=sessionmaker(engine,expire_on_commit=False)
class Base(DeclarativeBase): pass
def now(): return datetime.now(timezone.utc)
class Role(Base):
    __tablename__="roles"
    id:Mapped[int]=mapped_column(primary_key=True)
    name:Mapped[str]=mapped_column(String(30),unique=True)
class User(Base):
    __tablename__="users"
    id:Mapped[int]=mapped_column(primary_key=True)
    email:Mapped[str]=mapped_column(String(254),unique=True,index=True)
    password_hash:Mapped[str]=mapped_column(Text)
    name:Mapped[str]=mapped_column(String(100))
    role_id:Mapped[int]=mapped_column(ForeignKey("roles.id"))
    active:Mapped[bool]=mapped_column(default=True)
class CustomerProfile(Base):
    __tablename__="customer_profiles"
    id:Mapped[int]=mapped_column(primary_key=True)
    user_id:Mapped[int]=mapped_column(ForeignKey("users.id"),unique=True)
    phone:Mapped[str]=mapped_column(String(40),default="")
class LoanProduct(Base):
    __tablename__="loan_products"
    id:Mapped[int]=mapped_column(primary_key=True)
    name:Mapped[str]=mapped_column(String(100),unique=True)
    annual_rate:Mapped[float]=mapped_column(Float,default=20)
    max_amount:Mapped[float]=mapped_column(Float)
    max_months:Mapped[int]=mapped_column(Integer)
class CreditApplication(Base):
    __tablename__="applications"
    id:Mapped[int]=mapped_column(primary_key=True)
    customer_id:Mapped[int]=mapped_column(ForeignKey("customer_profiles.id"),index=True)
    product_id:Mapped[int]=mapped_column(ForeignKey("loan_products.id"))
    amount:Mapped[float]=mapped_column(Float)
    months:Mapped[int]=mapped_column(Integer)
    annual_rate:Mapped[float]=mapped_column(Float)
    status:Mapped[str]=mapped_column(String(30),default="Draft",index=True)
    features:Mapped[dict]=mapped_column(JSON,default=dict)
    created:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    updated:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now,onupdate=now)
    __table_args__=(CheckConstraint("amount>0"),CheckConstraint("months>0"),CheckConstraint("annual_rate>=0"),)
class IncomeRecord(Base):
    __tablename__="income_records"
    id:Mapped[int]=mapped_column(primary_key=True)
    application_id:Mapped[int]=mapped_column(ForeignKey("applications.id"),unique=True)
    monthly:Mapped[float]=mapped_column(Float)
    __table_args__=(CheckConstraint("monthly>0"),)
class DebtObligation(Base):
    __tablename__="debt_obligations"
    id:Mapped[int]=mapped_column(primary_key=True)
    application_id:Mapped[int]=mapped_column(ForeignKey("applications.id"),unique=True)
    monthly_payment:Mapped[float]=mapped_column(Float)
    __table_args__=(CheckConstraint("monthly_payment>=0"),)
class ApplicantDocument(Base):
    __tablename__="documents"
    id:Mapped[int]=mapped_column(primary_key=True)
    application_id:Mapped[int]=mapped_column(ForeignKey("applications.id"),index=True)
    filename:Mapped[str]=mapped_column(String(200))
    mime:Mapped[str]=mapped_column(String(80))
    sha256:Mapped[str]=mapped_column(String(64))
    size:Mapped[int]=mapped_column(Integer)
    verified:Mapped[bool]=mapped_column(default=False)
class CreditBureauReport(Base):
    __tablename__="bureau_reports"
    id:Mapped[int]=mapped_column(primary_key=True)
    application_id:Mapped[int]=mapped_column(ForeignKey("applications.id"),unique=True)
    external_id:Mapped[str]=mapped_column(String(100),unique=True)
    report:Mapped[dict]=mapped_column(JSON)
    retrieved:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
class ScoringResult(Base):
    __tablename__="scoring_results"
    id:Mapped[int]=mapped_column(primary_key=True)
    application_id:Mapped[int]=mapped_column(ForeignKey("applications.id"),index=True)
    probability:Mapped[float]=mapped_column(Float)
    category:Mapped[str]=mapped_column(String(30))
    score:Mapped[int]=mapped_column(Integer)
    model_version:Mapped[str]=mapped_column(String(100))
    factors:Mapped[dict]=mapped_column(JSON)
    route:Mapped[str]=mapped_column(String(100))
    created:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    __table_args__=(CheckConstraint("probability>=0 AND probability<=1"),)
class ReviewTask(Base):
    __tablename__="review_tasks"
    id:Mapped[int]=mapped_column(primary_key=True)
    application_id:Mapped[int]=mapped_column(ForeignKey("applications.id"),index=True)
    reviewer_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
    conclusion:Mapped[str]=mapped_column(Text)
    result:Mapped[str]=mapped_column(String(40))
    created:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
class CreditDecision(Base):
    __tablename__="decisions"
    id:Mapped[int]=mapped_column(primary_key=True)
    application_id:Mapped[int]=mapped_column(ForeignKey("applications.id"),unique=True)
    officer_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
    approved:Mapped[bool]=mapped_column(Boolean)
    reason:Mapped[str]=mapped_column(Text)
    created:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
class AuditEvent(Base):
    __tablename__="audit_events"
    id:Mapped[int]=mapped_column(primary_key=True)
    application_id:Mapped[int|None]=mapped_column(ForeignKey("applications.id"),index=True,nullable=True)
    user_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
    action:Mapped[str]=mapped_column(String(80))
    previous:Mapped[str]=mapped_column(String(40),default="")
    new:Mapped[str]=mapped_column(String(40),default="")
    details:Mapped[str]=mapped_column(Text,default="")
    created:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
class Notification(Base):
    __tablename__="notifications"
    id:Mapped[int]=mapped_column(primary_key=True)
    user_id:Mapped[int]=mapped_column(ForeignKey("users.id"),index=True)
    application_id:Mapped[int]=mapped_column(ForeignKey("applications.id"))
    text:Mapped[str]=mapped_column(Text)
    read:Mapped[bool]=mapped_column(default=False)
    created:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
