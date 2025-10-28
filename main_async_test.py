from fastapi import FastAPI, Depends, HTTPException
from fastapi_login import LoginManager
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession   # ✅ 1
from sqlalchemy.orm import declarative_base, sessionmaker
from passlib.context import CryptContext
from sqlalchemy import create_engine, Column, String, Integer,JSON,select  
import aiosqlite   # ✅ 2  可选，演示异步建表用
from contextlib import asynccontextmanager
import uvicorn

# ---------- 基础 ----------
app = FastAPI()
SECRET   = "change-me"
manager  = LoginManager(SECRET, token_url="/login", default_expiry=30*60)
pwd_ctx  = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ---------- 数据库（异步 SQLite） ----------
engine = create_async_engine("sqlite+aiosqlite:///./async_demo.db", echo=False)  # ✅ 3
Base   = declarative_base()

class User(Base):
    __tablename__ = "users"
    id   = Column(Integer, primary_key=True, index=True)
    name = Column(String(32), unique=True, index=True)
    hash = Column(String(128))

# 异步建表 ✅ 4
@asynccontextmanager
async def lifespan(app: FastAPI):
    # ---------- 启动逻辑 ----------
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield  # <-- 这里分隔 启动/清理
    # ---------- 可选的清理逻辑 ----------
    await engine.dispose()

app = FastAPI(lifespan=lifespan) 
# 异步 sessionmaker ✅ 5
AsyncSessionLocal = sessionmaker(
    bind=engine, class_=AsyncSession, expire_on_commit=False
)

# 依赖改为 async ✅ 6
async def get_db() -> any:
    async with AsyncSessionLocal() as db:
        yield db

# ---------- 用户加载 ----------
@manager.user_loader()
async def load_user(username: str, db: AsyncSession = Depends(get_db)):  # ✅ 7
    result = await db.execute(select(User).where(User.name == username))  # ✅ 8
    return result.scalars().first()

# ---------- 注册 ----------
@app.post("/register")
async def register(username: str, password: str,
                   db: AsyncSession = Depends(get_db)):  # ✅ 9
    if await load_user(username, db):  # ✅ 10
        raise HTTPException(400, "用户名已存在")
    db.add(User(name=username, hash=pwd_ctx.hash(password)))
    await db.commit()  # ✅ 11
    return {"msg": "注册成功", "username": username}

# ---------- 登录 ----------
@app.post("/login")
async def login(username: str, password: str,
                db: AsyncSession = Depends(get_db)):  # ✅ 12
    user = await load_user(username, db)  # ✅ 13
    if not user or not pwd_ctx.verify(password, user.hash):
        raise HTTPException(401, "账号或密码错误")
    token = manager.create_access_token(data={"sub": username})
    return {"access_token": token, "token_type": "bearer"}

# ---------- 受保护路由 ----------
@app.get("/me", dependencies=[Depends(manager)])
async def me(username: str = Depends(manager)):  # ✅ 14
    return {"uid": username, "msg": "已登录"}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)