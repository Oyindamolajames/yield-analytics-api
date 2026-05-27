import io
import pandas as pd
from contextlib import asynccontextmanager
from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from typing import List, Optional
 
from database import engine, Base
import db_models
from auth import (
    hash_password, verify_password, create_access_token,
    get_current_user, get_db, require_pro
)
from schemas import (
    UserRegister, UserResponse, TokenResponse,
    CropSummary, RegionSummary, SeasonSummary,
    YieldPredictionInput, YieldPredictionOutput,
    UploadResponse, DatasetStats
)
import data_processor as dp
from ml_model import predictor

@asynccontextmanager
async def lifespan(app: FastAPI):
    print('Starting up...')
    Base.metadata.create_all(bind=engine)
    predictor.load_from_disk()
    yield
    print('Shutting down...')


app = FastAPI(
    title='Yield Analytics API',
    description='Phase 3 — JWT + Analytics + joblib + TDD',
    version='1.0.0',
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'], allow_methods=['*'], allow_headers=['*'],
)

current_dataset: Optional[pd.DataFrame] = None
 
def get_dataset() -> pd.DataFrame:
    if current_dataset is None:
        raise HTTPException(status_code=400,
            detail='No dataset uploaded. POST a CSV to /upload first.')
    return current_dataset

@app.get('/')
def root():
    return {
        'message': 'Yield Analytics API',
        'status': 'dataset_loaded' if current_dataset is not None else 'no_dataset',
        'rows': len(current_dataset) if current_dataset is not None else 0
    }

@app.post('/auth/register', response_model=UserResponse, status_code=201)
def register(user: UserRegister, db: Session = Depends(get_db)):
    # Check if email already exist
    if db.query(db_models.User).filter(
            db_models.User.username == user.username).first():
        raise HTTPException(status_code=400, detail='Username already taken')
    # Check if email is already taken
    if db.query(db_models.User).filter(
            db_models.User.email == user.email).first():
        raise HTTPException(status_code=400, detail='Email already registered')
    # Add user to the database
    db_user = db_models.User(
        username=user.username, email=user.email,
        hashed_password=hash_password(user.password)
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    return db_user

@app.post('/auth/login', response_model=TokenResponse)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.query(db_models.User).filter(
        db_models.User.username == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401,
            detail='Incorrect username or password')
    token = create_access_token(data={'sub': user.username})
    return TokenResponse(access_token=token, token_type='bearer')

@app.get('/auth/me', response_model=UserResponse)
def get_me(current_user: db_models.User = Depends(get_current_user)):
    return current_user

@app.post('/admin/upgrade/{username}')
def upgrade_user(username: str, db: Session = Depends(get_db)):
    user = db.query(db_models.User).filter(
        db_models.User.username == username).first()
    if not user:
        raise HTTPException(status_code=404, detail='User not found')
    user.tier = 'pro'
    db.commit()
    db.refresh(user)
    return {'message': f'{username} upgraded to pro', 'tier': user.tier}

@app.post('/upload', response_model=UploadResponse)
async def upload_dataset(
    file: UploadFile = File(...),
    current_user: db_models.User = Depends(get_current_user)
):
    global current_dataset
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail='Only CSV files accepted')
    file_bytes = await file.read()
    try:
        current_dataset = dp.parse_csv(file_bytes)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return UploadResponse(
        message=f'Dataset uploaded by {current_user.username}',
        rows_processed=len(current_dataset),
        columns=list(current_dataset.columns),
        crops_found=sorted(current_dataset['crop_name'].unique().tolist())
    )


@app.get('/stats', response_model=DatasetStats)
def get_stats(current_user: db_models.User = Depends(get_current_user)):
    return dp.get_dataset_stats(get_dataset())

@app.get('/analytics/by-crop', response_model=List[CropSummary])
def analytics_by_crop(
    current_user: db_models.User = Depends(get_current_user)):
    return dp.summarise_by_crop(get_dataset())

@app.get('/analytics/by-region', response_model=List[RegionSummary])
def analytics_by_region(
    current_user: db_models.User = Depends(get_current_user)):
    return dp.summarise_by_region(get_dataset())
 
@app.get('/analytics/by-season', response_model=List[SeasonSummary])
def analytics_by_season(
    current_user: db_models.User = Depends(get_current_user)):
    return dp.summarise_by_season(get_dataset())

@app.get('/analytics/trend')
def yield_trend(
    crop_name: Optional[str] = None,
    current_user: db_models.User = Depends(get_current_user)
):
    return dp.get_yield_trend(get_dataset(), crop_name)
 
@app.get('/data')
def get_raw_data(
    crop_name: Optional[str] = None,
    region: Optional[str] = None,
    season: Optional[str] = None,
    current_user: db_models.User = Depends(get_current_user)
):
    df = get_dataset()
    if crop_name:
        df = df[df['crop_name'].str.lower() == crop_name.lower()]
    if region:
        df = df[df['region'].str.lower() == region.lower()]
    if season:
        df = df[df['season'].str.lower() == season.lower()]
    return df.to_dict(orient='records')
 
@app.post('/model/train')
async def train_model(
    file: UploadFile = File(...),
    current_user: db_models.User = Depends(get_current_user)
):
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail='Only CSV files accepted')
    file_bytes = await file.read()
    try:
        stats = predictor.train(file_bytes, trained_by=current_user.username)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {
        'message': f'Model trained by {current_user.username}',
        'training_stats': stats
    }
 
@app.post('/model/predict', response_model=YieldPredictionOutput)
def predict_yield(
    input_data: YieldPredictionInput,
    current_user: db_models.User = Depends(require_pro)
):
    if not predictor.is_trained:
        raise HTTPException(status_code=400, detail='Model not trained.')
    try:
        result = predictor.predict(input_data.model_dump())
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))
    return result
 
@app.get('/model/info')
def model_info(current_user: db_models.User = Depends(get_current_user)):
    return predictor.get_model_info()