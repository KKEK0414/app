from fastapi import FastAPI, APIRouter, HTTPException, Depends
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from typing import List
import socketio
from models import (
    User, UserCreate, UserLogin, UserResponse,
    Project, ProjectCreate, ProjectUpdate,
    CodeExecutionRequest, CodeExecutionResult,
    AIAssistantRequest, RoomMessage
)
from auth import hash_password, verify_password, create_token, get_current_user
from judge0_client import judge0_client
from ai_assistant import ai_assistant

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI(title="LiveCode+ API")
api_router = APIRouter(prefix="/api")

sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins='*',
    logger=True,
    engineio_logger=True
)

rooms = {}

@sio.event
async def connect(sid, environ):
    logging.info(f"Client connected: {sid}")

@sio.event
async def disconnect(sid):
    logging.info(f"Client disconnected: {sid}")
    for room_id, room_data in rooms.items():
        if sid in room_data['users']:
            username = room_data['users'][sid]
            del room_data['users'][sid]
            await sio.emit('user_left', {'username': username}, room=room_id)

@sio.event
async def join_room(sid, data):
    room_id = data['room_id']
    username = data['username']
    
    if room_id not in rooms:
        rooms[room_id] = {'users': {}, 'code': '', 'language': 'python'}
    
    rooms[room_id]['users'][sid] = username
    await sio.enter_room(sid, room_id)
    
    await sio.emit('user_joined', {
        'username': username,
        'users': list(rooms[room_id]['users'].values()),
        'code': rooms[room_id]['code'],
        'language': rooms[room_id]['language']
    }, room=room_id)

@sio.event
async def code_change(sid, data):
    room_id = data['room_id']
    code = data['code']
    
    if room_id in rooms:
        rooms[room_id]['code'] = code
        await sio.emit('code_update', {'code': code, 'user_sid': sid}, room=room_id, skip_sid=sid)

@sio.event
async def cursor_position(sid, data):
    room_id = data['room_id']
    position = data['position']
    username = rooms[room_id]['users'].get(sid, 'Anonymous')
    
    await sio.emit('cursor_update', {
        'username': username,
        'position': position,
        'user_sid': sid
    }, room=room_id, skip_sid=sid)

@sio.event
async def language_change(sid, data):
    room_id = data['room_id']
    language = data['language']
    
    if room_id in rooms:
        rooms[room_id]['language'] = language
        await sio.emit('language_update', {'language': language}, room=room_id, skip_sid=sid)

@api_router.post("/auth/register", response_model=dict)
async def register(user_data: UserCreate):
    existing_user = await db.users.find_one({"email": user_data.email}, {"_id": 0})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user = User(
        email=user_data.email,
        username=user_data.username,
        password_hash=hash_password(user_data.password)
    )
    
    user_dict = user.model_dump()
    user_dict['created_at'] = user_dict['created_at'].isoformat()
    
    await db.users.insert_one(user_dict)
    
    token = create_token(user.id, user.email, user.username)
    return {"token": token, "user": UserResponse(**user.model_dump())}

@api_router.post("/auth/login", response_model=dict)
async def login(credentials: UserLogin):
    user_data = await db.users.find_one({"email": credentials.email}, {"_id": 0})
    if not user_data:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not verify_password(credentials.password, user_data['password_hash']):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    token = create_token(user_data['id'], user_data['email'], user_data['username'])
    return {"token": token, "user": UserResponse(**user_data)}

@api_router.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    user_data = await db.users.find_one({"id": current_user['user_id']}, {"_id": 0})
    if not user_data:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse(**user_data)

@api_router.post("/projects", response_model=Project)
async def create_project(project_data: ProjectCreate, current_user: dict = Depends(get_current_user)):
    project = Project(
        user_id=current_user['user_id'],
        name=project_data.name,
        language=project_data.language,
        code=project_data.code,
        stdin=project_data.stdin or ""
    )
    
    project_dict = project.model_dump()
    project_dict['created_at'] = project_dict['created_at'].isoformat()
    project_dict['updated_at'] = project_dict['updated_at'].isoformat()
    
    await db.projects.insert_one(project_dict)
    return project

@api_router.get("/projects", response_model=List[Project])
async def get_projects(current_user: dict = Depends(get_current_user)):
    projects = await db.projects.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    return projects

@api_router.get("/projects/{project_id}", response_model=Project)
async def get_project(project_id: str, current_user: dict = Depends(get_current_user)):
    project = await db.projects.find_one({"id": project_id, "user_id": current_user['user_id']}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project

@api_router.put("/projects/{project_id}", response_model=Project)
async def update_project(project_id: str, update_data: ProjectUpdate, current_user: dict = Depends(get_current_user)):
    project = await db.projects.find_one({"id": project_id, "user_id": current_user['user_id']}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    update_dict = {k: v for k, v in update_data.model_dump().items() if v is not None}
    if update_dict:
        from datetime import datetime, timezone
        update_dict['updated_at'] = datetime.now(timezone.utc).isoformat()
        await db.projects.update_one({"id": project_id}, {"$set": update_dict})
    
    updated_project = await db.projects.find_one({"id": project_id}, {"_id": 0})
    return updated_project

@api_router.delete("/projects/{project_id}")
async def delete_project(project_id: str, current_user: dict = Depends(get_current_user)):
    result = await db.projects.delete_one({"id": project_id, "user_id": current_user['user_id']})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"message": "Project deleted successfully"}

@api_router.post("/execute", response_model=dict)
async def execute_code(request: CodeExecutionRequest):
    try:
        submission = judge0_client.submit_code(
            source_code=request.source_code,
            language=request.language,
            stdin=request.stdin,
            cpu_time_limit=request.cpu_time_limit,
            memory_limit=request.memory_limit
        )
        return {"token": submission.get("token"), "message": "Code submitted successfully"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@api_router.get("/execute/{token}", response_model=CodeExecutionResult)
async def get_execution_result(token: str):
    try:
        result = judge0_client.wait_for_submission(token, max_wait_time=30)
        return CodeExecutionResult(
            token=token,
            stdout=result.get('stdout'),
            stderr=result.get('stderr'),
            compile_output=result.get('compile_output'),
            time=float(result.get('time', 0)) if result.get('time') else None,
            memory=result.get('memory'),
            status=result.get('status', {}),
            exit_code=result.get('exit_code')
        )
    except TimeoutError:
        raise HTTPException(status_code=504, detail="Execution timed out")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@api_router.post("/ai/assist")
async def ai_assist(request: AIAssistantRequest):
    try:
        response = await ai_assistant.get_response(
            user_message=request.message,
            code_context=request.code_context,
            language=request.language
        )
        return {"response": response}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

socket_app = socketio.ASGIApp(sio, app)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()