"""用户管理、偏好与决策模块"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, Field
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    create_engine,
    select,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    sessionmaker,
)
from sqlalchemy.types import JSON

from app.config import settings


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(32), default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    preference: Mapped[Optional["UserPreference"]] = relationship(
        "UserPreference",
        back_populates="user",
        cascade="all, delete-orphan",
        uselist=False,
    )


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )

    preference_1: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    preference_2: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    decision_style: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    risk_tolerance: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    language: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    timezone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    extra: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    user: Mapped["User"] = relationship("User", back_populates="preference")


@lru_cache(maxsize=1)
def _get_engine():
    url = settings.APP_DB_URL
    connect_args: Dict[str, Any] = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    return create_engine(url, connect_args=connect_args)


def reset_engine_cache() -> None:
    _get_engine.cache_clear()


def _get_sessionmaker():
    return sessionmaker(bind=_get_engine(), autoflush=False, autocommit=False)


def init_db() -> None:
    if settings.APP_DB_URL.startswith("sqlite"):
        url = settings.APP_DB_URL
        if url.startswith("sqlite+pysqlite:///"):
            db_path = url.split("sqlite+pysqlite:///", 1)[1]
            if db_path and ":memory:" not in db_path:
                try:
                    from pathlib import Path

                    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
                except Exception:
                    pass

    Base.metadata.create_all(bind=_get_engine())


def get_db() -> Session:
    SessionLocal = _get_sessionmaker()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)


def _hash_password(password: str) -> str:
    return pwd_context.hash(password)


def _verify_password(password: str, hashed_password: str) -> bool:
    return pwd_context.verify(password, hashed_password)


def _create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "exp": expire,
        "iat": now,
    }
    return jwt.encode(
        payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM
    )


def _decode_token(token: str) -> Dict[str, Any]:
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        options={"verify_aud": False},
    )


def _raise_unauthorized(detail: str = "未授权") -> None:
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        _raise_unauthorized()

    token = credentials.credentials
    try:
        payload = _decode_token(token)
        user_id = payload.get("sub")
        if not user_id:
            _raise_unauthorized("无效令牌")
    except JWTError:
        _raise_unauthorized("无效令牌")

    user = db.get(User, int(user_id))
    if user is None or not user.is_active:
        _raise_unauthorized("用户不存在或已禁用")
    return user


def require_role(*roles: str):
    def _dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="权限不足",
            )
        return user

    return _dep


class UserRegisterIn(BaseModel):
    email: str
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=128)


class UserLoginIn(BaseModel):
    username_or_email: str
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    username: str
    role: str
    is_active: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class PreferenceIn(BaseModel):
    preference_1: Optional[str] = None
    preference_2: Optional[str] = None
    decision_style: Optional[str] = None
    risk_tolerance: Optional[str] = None
    language: Optional[str] = None
    timezone: Optional[str] = None
    extra: Optional[Dict[str, Any]] = None


class PreferenceOut(BaseModel):
    user_id: int
    preference_1: Optional[str]
    preference_2: Optional[str]
    decision_style: Optional[str]
    risk_tolerance: Optional[str]
    language: Optional[str]
    timezone: Optional[str]
    extra: Dict[str, Any]
    updated_at: datetime


class RuleModel(BaseModel):
    id: str
    when: Dict[str, Any] = Field(default_factory=dict)
    then: Dict[str, Any] = Field(default_factory=dict)
    weight: float = 1.0


class DecisionRequest(BaseModel):
    goal: str
    context: Dict[str, Any] = Field(default_factory=dict)
    rules: Optional[List[RuleModel]] = None


class DecisionResult(BaseModel):
    recommendation: Dict[str, Any]
    applied_rules: List[Dict[str, Any]]
    graph: Dict[str, Any]


def _user_to_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        username=user.username,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
    )


def _pref_to_out(pref: UserPreference) -> PreferenceOut:
    return PreferenceOut(
        user_id=pref.user_id,
        preference_1=pref.preference_1,
        preference_2=pref.preference_2,
        decision_style=pref.decision_style,
        risk_tolerance=pref.risk_tolerance,
        language=pref.language,
        timezone=pref.timezone,
        extra=pref.extra or {},
        updated_at=pref.updated_at,
    )


def _match_when(
    when: Dict[str, Any], facts: Dict[str, Any]
) -> Tuple[bool, List[Dict[str, Any]]]:
    checks: List[Dict[str, Any]] = []
    for k, expected in (when or {}).items():
        actual = facts.get(k)
        ok = actual == expected
        checks.append({"key": k, "expected": expected, "actual": actual, "ok": ok})
        if not ok:
            return False, checks
    return True, checks


class DecisionEngine:
    def evaluate(
        self,
        preferences: Dict[str, Any],
        decision_input: Dict[str, Any],
        rules: Optional[List[RuleModel]] = None,
    ) -> DecisionResult:
        rules_list = rules or self._default_rules()
        facts = {**(preferences or {}), **(decision_input.get("context") or {})}

        nodes: List[Dict[str, Any]] = [{"id": "input", "type": "input"}]
        edges: List[Dict[str, Any]] = []
        applied: List[Dict[str, Any]] = []
        recommendation: Dict[str, Any] = {"goal": decision_input.get("goal")}

        for r in rules_list:
            matched, checks = _match_when(r.when, facts)
            nodes.append(
                {
                    "id": f"rule:{r.id}",
                    "type": "rule",
                    "matched": matched,
                    "weight": r.weight,
                }
            )
            edges.append({"from": "input", "to": f"rule:{r.id}"})

            if matched:
                for k, v in (r.then or {}).items():
                    recommendation[k] = v
                applied.append(
                    {
                        "id": r.id,
                        "when": r.when,
                        "then": r.then,
                        "weight": r.weight,
                        "checks": checks,
                    }
                )

        nodes.append({"id": "result", "type": "result"})
        for r in rules_list:
            edges.append({"from": f"rule:{r.id}", "to": "result"})

        return DecisionResult(
            recommendation=recommendation,
            applied_rules=applied,
            graph={"nodes": nodes, "edges": edges},
        )

    def _default_rules(self) -> List[RuleModel]:
        return [
            RuleModel(
                id="language_preference",
                when={"language": "zh-CN"},
                then={"response_language": "zh-CN"},
                weight=1.0,
            ),
            RuleModel(
                id="risk_low",
                when={"risk_tolerance": "low"},
                then={"strategy": "conservative"},
                weight=1.0,
            ),
            RuleModel(
                id="risk_high",
                when={"risk_tolerance": "high"},
                then={"strategy": "aggressive"},
                weight=1.0,
            ),
        ]


decision_engine = DecisionEngine()


router = APIRouter(prefix="/api", tags=["users"])


@router.post("/auth/register", response_model=TokenOut)
def register(payload: UserRegisterIn, db: Session = Depends(get_db)):
    try:
        normalized = validate_email(payload.email, check_deliverability=False)
        email = normalized.normalized
    except EmailNotValidError:
        raise HTTPException(status_code=400, detail="邮箱格式不正确")

    existing = db.scalar(
        select(User).where((User.email == email) | (User.username == payload.username))
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="邮箱或用户名已被占用")

    user = User(
        email=email,
        username=payload.username,
        hashed_password=_hash_password(payload.password),
        role="user",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    pref = UserPreference(user_id=user.id, extra={})
    db.add(pref)
    db.commit()

    token = _create_access_token(user)
    return TokenOut(access_token=token, user=_user_to_out(user))


@router.post("/auth/login", response_model=TokenOut)
def login(payload: UserLoginIn, db: Session = Depends(get_db)):
    ident = payload.username_or_email.strip()
    user = db.scalar(
        select(User).where((User.username == ident) | (User.email == ident))
    )
    if user is None:
        raise HTTPException(status_code=400, detail="用户名或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="用户已禁用")
    if not _verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="用户名或密码错误")

    token = _create_access_token(user)
    return TokenOut(access_token=token, user=_user_to_out(user))


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return _user_to_out(user)


@router.get("/preferences/me", response_model=PreferenceOut)
def get_my_preferences(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    if pref is None:
        pref = UserPreference(user_id=user.id, extra={})
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return _pref_to_out(pref)


@router.put("/preferences/me", response_model=PreferenceOut)
def update_my_preferences(
    payload: PreferenceIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    if pref is None:
        pref = UserPreference(user_id=user.id, extra={})
        db.add(pref)
        db.commit()
        db.refresh(pref)

    data = payload.model_dump(exclude_unset=True)
    if "extra" in data and data["extra"] is None:
        data.pop("extra")

    for k, v in data.items():
        setattr(pref, k, v)
    pref.updated_at = datetime.now(timezone.utc)
    db.add(pref)
    db.commit()
    db.refresh(pref)
    return _pref_to_out(pref)


@router.post("/decision/evaluate", response_model=DecisionResult)
def evaluate_decision(
    payload: DecisionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    pref_dict: Dict[str, Any] = {}
    if pref is not None:
        pref_dict = {
            "preference_1": pref.preference_1,
            "preference_2": pref.preference_2,
            "decision_style": pref.decision_style,
            "risk_tolerance": pref.risk_tolerance,
            "language": pref.language,
            "timezone": pref.timezone,
            **(pref.extra or {}),
        }

    rules = payload.rules
    if rules is None and pref is not None:
        raw_rules = (pref.extra or {}).get("rules")
        if isinstance(raw_rules, list):
            try:
                rules = [RuleModel.model_validate(r) for r in raw_rules]
            except Exception:
                rules = None

    return decision_engine.evaluate(
        preferences=pref_dict,
        decision_input=payload.model_dump(),
        rules=rules,
    )


@router.get("/admin/users", response_model=List[UserOut])
def list_users(
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    users = db.scalars(select(User).order_by(User.id.asc())).all()
    return [_user_to_out(u) for u in users]
