from pydantic import BaseModel
from typing import Optional, List
 
class UserRegister(BaseModel):
    username: str
    email: str
    password: str
 
class UserResponse(BaseModel):
    username: str
    email: str
    tier: str
 
class TokenResponse(BaseModel):
    access_token: str
    token_type: str
 
class CropSummary(BaseModel):
    crop_name: str
    total_area_hectares: float
    total_yield_tonnes: float
    average_yield_tonnes: float
    average_rainfall_mm: float
    average_temperature_celsius: float
    record_count: int
 
class RegionSummary(BaseModel):
    region: str
    total_yield_tonnes: float
    average_yield_tonnes: float
    record_count: int
 
class SeasonSummary(BaseModel):
    season: str
    total_yield_tonnes: float
    average_yield_tonnes: float
    record_count: int
 
class YieldPredictionInput(BaseModel):
    crop_name: str
    region: str
    season: str
    area_hectares: float
    rainfall_mm: float
    temperature_celsius: float
    fertilizer_kg_per_ha: float
 
class YieldPredictionOutput(BaseModel):
    crop_name: str
    predicted_yield_tonnes: float
    predicted_yield_per_hectare: float
    confidence: str

 
class UploadResponse(BaseModel):
    message: str
    rows_processed: int
    columns: List[str]
    crops_found: List[str]
 
class DatasetStats(BaseModel):
    total_records: int
    total_crops: int
    total_regions: int
    total_area_hectares: float
    total_yield_tonnes: float
    average_yield_per_hectare: float