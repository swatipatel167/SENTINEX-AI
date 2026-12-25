from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.security import (
    check_login_rate_limit,
    create_access_token,
    hash_password,
    reset_login_rate_limit,
    verify_password,
)
from app.db.models import ClientAccount, User
from app.db.session import get_db
from app.schemas.models import LoginRequest, SignupRequest, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])
settings = get_settings()


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.COOKIE_NAME,
        value=token,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
        max_age=settings.JWT_EXPIRE_MINUTES * 60,
        path="/",
    )


def _user_to_out(user: User, db: Session) -> UserOut:
    client = None
    if user.role == "customer":
        client = db.query(ClientAccount).filter(ClientAccount.user_id == user.id).first()
    return UserOut(
        id=user.id,
        email=user.email,
        role=user.role,
        full_name=user.full_name,
        client_id=client.id if client else None,
        company_name=client.company_name if client else None,
        created_at=user.created_at,
    )


@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def signup_customer(payload: SignupRequest, response: Response, db: Session = Depends(get_db)):
    # Public signup is STRICTLY for SME customers. Reject privilege escalation attempts loudly.
    if payload.role is not None and payload.role.lower() != "customer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration cannot create elevated/admin accounts.",
        )

    email_norm = payload.email.lower().strip()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    # Hardcode role='customer' server-side
    user = User(
        email=email_norm,
        password_hash=hash_password(payload.password),
        role="customer",
        full_name=payload.full_name.strip(),
    )
    db.add(user)
    db.flush()

    client = ClientAccount(
        user_id=user.id,
        company_name=payload.company_name.strip(),
        contact_name=payload.full_name.strip(),
        email=email_norm,
        phone=payload.phone.strip(),
        industry=payload.industry.strip() or "General SME",
        city=payload.city.strip(),
        state=payload.state.strip(),
        currency="INR",
    )
    db.add(client)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email, user.role, user.full_name)
    _set_auth_cookie(response, token)
    return _user_to_out(user, db)


@router.post("/login", response_model=UserOut)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    email_norm = payload.email.lower().strip()
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:{email_norm}"

    if not check_login_rate_limit(rate_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please wait a minute and try again.",
        )

    user = db.query(User).filter(User.email == email_norm).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # Enforce strict portal separation UX + server verification
    if payload.expected_portal == "admin" and user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account does not have Platform Owner (Admin) access. Please switch to the Customer Portal tab.",
        )

    reset_login_rate_limit(rate_key)
    token = create_access_token(user.id, user.email, user.role, user.full_name)
    _set_auth_cookie(response, token)
    return _user_to_out(user, db)


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(key=settings.COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _user_to_out(current_user, db)
