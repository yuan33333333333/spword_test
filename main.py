from fastapi import FastAPI, Depends, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel
from fastapi_login import LoginManager
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import create_engine, Column, String, Integer
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from passlib.context import CryptContext
import uvicorn

app = FastAPI()


SECRET = "change-me"                      # 放环境变量
manager = LoginManager(SECRET, token_url="/login", use_cookie=True, default_expiry=7 * 24 * 60 * 60)

# 1. 假用户库
users = {"alice": {"password": "123456"}}

@manager.user_loader()
def load_user(username: str):
    return users.get(username)

# 2. 登录 → 自动发 **长期** token（默认 7 天，可改）
@app.post("/login")
def login(data: OAuth2PasswordRequestForm = Depends()):
    user = load_user(data.username)
    if not user or data.password != user["password"]:
        raise manager.not_authenticated_exception
    token = manager.create_access_token(data={"sub": data.username})
    return {"access_token": token, "token_type": "bearer"}

# 3. 保护路由
@app.get("/me", dependencies=[Depends(manager)])
def me(user=Depends(manager)):
    return {"uid": user, "msg": "已登录"}      
if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)