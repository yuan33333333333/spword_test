from fastapi import FastAPI, Depends, Form, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from fastapi_login import LoginManager
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import create_engine, Column, String, Integer,JSON
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from passlib.context import CryptContext
from datetime import timedelta
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# ---------- 基础 ----------
app = FastAPI()
SECRET   = "change-me"
manager  = LoginManager(SECRET, token_url="/login", default_expiry=timedelta(minutes=60*24*7))
pwd_ctx  = CryptContext(schemes=["bcrypt"], deprecated="auto")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],      # * 表示允许任何来源；生产换成具体域名
    allow_credentials=True,
    allow_methods=["*"],      # 允许所有 HTTP 方法
    allow_headers=["*"],      # 允许所有请求头
)
# ---------- 数据库（同步 SQLite） ----------
engine = create_engine("sqlite:///./sync_demo.db", echo=False)
Base   = declarative_base()

class User(Base):
    __tablename__ = "users"
    id   = Column(Integer, primary_key=True, index=True)
    name = Column(String(32), unique=True, index=True)
    hash = Column(String(128))

Base.metadata.create_all(bind=engine)   # 同步建表
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

def get_db() -> any:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ---------- 用户加载 ----------
@manager.user_loader()
def load_user(username: str, db: Session = Depends(get_db)):
    with next(get_db()) as db:
        return db.query(User).filter(User.name == username).first()

# ---------- 注册 ----------
@app.post("/register")
def register(data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    if load_user(data.username, db):
        raise HTTPException(400, "用户名已存在")
    print(data.username, data.password)
    print(len(data.password.encode()))
    db.add(User(name=data.username, hash=pwd_ctx.hash(data.password)))
    db.commit()
    return {"msg": "注册成功", "username": data.username}




@app.post("/login")
def login(data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = load_user(data.username, db)
    if not user or not pwd_ctx.verify(data.password, user.hash):
        raise HTTPException(401, "账号或密码错误")
    token = manager.create_access_token(data={"sub": data.username})
    return {"access_token": token, "token_type": "bearer"}

# ---------- 受保护路由 ----------
@app.get("/me", dependencies=[Depends(manager)])
def me(username: str = Depends(manager)):
    return {"uid": username, "msg": "已登录"}   
if __name__ == "__main__":
    uvicorn.run(app, host="192.168.1.8", port=8090)