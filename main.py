from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import SQLModel, Field, Session, create_engine, select
from typing import Optional, List
from datetime import datetime
import os, uuid, xml.etree.ElementTree as ET

DATABASE_URL = os.environ.get('DATABASE_URL', 'sqlite:///./data.db')
engine = create_engine(DATABASE_URL, echo=False, connect_args={} if DATABASE_URL.startswith('sqlite') else {"pool_pre_ping": True})

app = FastAPI(title="PHONIX Lite Demo Backend")

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class Project(SQLModel, table=True):
    id: str = Field(default_factory=lambda: 'p-' + uuid.uuid4().hex[:8], primary_key=True)
    name: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

class Task(SQLModel, table=True):
    id: str = Field(default_factory=lambda: 't-' + uuid.uuid4().hex[:8], primary_key=True)
    project_id: str
    name: str
    percent_complete: Optional[int] = 0

def init_db():
    SQLModel.metadata.create_all(engine)

@app.on_event('startup')
def on_startup():
    init_db()

def get_session():
    with Session(engine) as session:
        yield session

@app.get('/health')
def health():
    return {'status':'ok'}

@app.post('/projects')
def create_project(name: str = Form(...), session: Session = Depends(get_session)):
    p = Project(name=name)
    session.add(p); session.commit(); session.refresh(p)
    return p

@app.get('/projects', response_model=List[Project])
def list_projects(session: Session = Depends(get_session)):
    return session.exec(select(Project)).all()

@app.post('/projects/{pid}/import_msp')
def import_msp(pid: str, file: UploadFile = File(...), session: Session = Depends(get_session)):
    if not session.get(Project, pid):
        raise HTTPException(404, 'project not found')
    content = file.file.read()
    try:
        root = ET.fromstring(content)
        tasks = []
        for t in root.findall('.//Task'):
            name = t.find('Name')
            if name is None: continue
            task = Task(project_id=pid, name=name.text or 'Untitled')
            session.add(task); tasks.append(task)
        session.commit()
        return {'imported': len(tasks)}
    except ET.ParseError:
        raise HTTPException(400, 'invalid xml')
