# Phase 02 — Auth System, RBAC, JWT, User Routes

## Read first
Read CLAUDE.md and check STATUS.md. Phase 01 must be DONE before starting this.

## What this phase builds
- JWT token creation and verification (auth/service.py)
- FastAPI dependency: get_current_user, require_role()
- POST /auth/register and POST /auth/login routes
- Pydantic schemas for all auth + user objects
- Protected /users/me route to verify auth works

---

## Task 1 — schemas.py (auth + user schemas)

File: /backend/app/schemas.py

Create these Pydantic v2 models:

```python
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime
from enum import Enum

class Role(str, Enum):
    executive = "executive"
    chief_of_staff = "chief_of_staff"
    assistant = "assistant"
    guest = "guest"

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: Role

class UserOut(BaseModel):
    id: str
    name: str
    email: str
    role: Role
    project_ids: List[str]
    created_at: datetime
    model_config = {"from_attributes": True}

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

class TokenData(BaseModel):
    user_id: str
    role: str
    name: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str
```

---

## Task 2 — auth/service.py

File: /backend/app/auth/service.py

```python
from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext
from app.config import settings
from app.schemas import TokenData

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)

def decode_token(token: str) -> TokenData:
    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    return TokenData(
        user_id=payload["user_id"],
        role=payload["role"],
        name=payload["name"]
    )
```

---

## Task 3 — auth/dependencies.py

File: /backend/app/auth/dependencies.py

```python
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models import User
from app.auth.service import decode_token

bearer = HTTPBearer()

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db: AsyncSession = Depends(get_db)
) -> User:
    try:
        token_data = decode_token(credentials.credentials)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    result = await db.execute(select(User).where(User.id == token_data.user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

def require_role(*allowed_roles: str):
    async def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Role '{current_user.role}' is not permitted for this action"
            )
        return current_user
    return checker
```

---

## Task 4 — auth/router.py

File: /backend/app/auth/router.py

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models import User
from app.schemas import UserCreate, UserOut, Token, LoginRequest
from app.auth.service import hash_password, verify_password, create_access_token
from app.auth.dependencies import get_current_user
from uuid import uuid4

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register", response_model=Token)
async def register(data: UserCreate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == data.email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        id=str(uuid4()),
        name=data.name,
        email=data.email,
        hashed_password=hash_password(data.password),
        role=data.role.value,
        project_ids=[]
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    token = create_access_token({"user_id": user.id, "role": user.role, "name": user.name})
    return Token(access_token=token, user=UserOut.model_validate(user))

@router.post("/login", response_model=Token)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token({"user_id": user.id, "role": user.role, "name": user.name})
    return Token(access_token=token, user=UserOut.model_validate(user))

@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)
```

---

## Task 5 — Wire auth router into main.py

Edit /backend/app/main.py — add:
```python
from app.auth.router import router as auth_router
app.include_router(auth_router)
```

---

## Verification tests

```bash
# Start server (ensure Phase 01 DB + seed is present)
uvicorn app.main:app --reload

# 1. Login as executive
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@exec.ai","password":"exec123"}'
# Expected: access_token + user object with role=executive

# 2. Save the token
TOKEN="<paste token from above>"

# 3. Call /auth/me
curl http://localhost:8000/auth/me \
  -H "Authorization: Bearer $TOKEN"
# Expected: alice's user object

# 4. Login as guest
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"eve@exec.ai","password":"guest123"}'
# Expected: role=guest

# 5. Try bad password
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@exec.ai","password":"wrong"}'
# Expected: 401 Invalid credentials

# 6. Try expired/invalid token
curl http://localhost:8000/auth/me \
  -H "Authorization: Bearer invalid.token.here"
# Expected: 401
```

## Mark done in STATUS.md
Status: DONE
Summary: JWT auth, RBAC dependency, login/register/me endpoints working
