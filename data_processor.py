import pandas as pd
import io
from typing import Optional


def parse_csv(file_bytes: bytes) -> pd.DataFrame:
    required_columns = {
        'crop_name', 'region', 'season', 'area_hectares',
        'yield_tonnes', 'rainfall_mm', 'temperature_celsius',
        'fertilizer_kg_per_ha'
    }
    try:
        df = pd.read_csv(io.BytesIO(file_bytes))
    except Exception as e:
        raise ValueError(f'Could not parse CSV: {str(e)}')
    missing = required_columns - set(df.columns)
    if missing:
        raise ValueError(f'Missing required columns: {missing}')
    df = df.dropna(subset=['yield_tonnes', 'area_hectares'])
    for col in ['crop_name', 'region', 'season']:
        df[col] = df[col].str.strip().str.title()
    return df


def summarise_by_crop(df: pd.DataFrame) -> list[dict]:
    grouped = df.groupby('crop_name').agg(
        total_area_hectares=('area_hectares', 'sum'),
        total_yield_tonnes=('yield_tonnes', 'sum'),
        average_yield_tonnes=('yield_tonnes', 'mean'),
        average_rainfall_mm=('rainfall_mm', 'mean'),
        average_temperature_celsius=('temperature_celsius', 'mean'),
        record_count=('yield_tonnes', 'count')
    ).reset_index()
    return grouped.round(2).to_dict(orient='records')


def summarise_by_region(df: pd.DataFrame) -> list[dict]:
    grouped = df.groupby('region').agg(
        total_yield_tonnes=('yield_tonnes', 'sum'),
        average_yield_tonnes=('yield_tonnes', 'mean'),
        record_count=('yield_tonnes', 'count')
    ).reset_index()
    return grouped.round(2).to_dict(orient='records')

def summarise_by_season(df: pd.DataFrame) -> list[dict]:
    grouped = df.groupby('season').agg(
        total_yield_tonnes=('yield_tonnes', 'sum'),
        average_yield_tonnes=('yield_tonnes', 'mean'),
        record_count=('yield_tonnes', 'count')
    ).reset_index()
    return grouped.round(2).to_dict(orient='records')


def get_dataset_stats(df: pd.DataFrame) -> dict:
    return {
        'total_records': len(df),
        'total_crops': df['crop_name'].nunique(),
        'total_regions': df['region'].nunique(),
        'total_area_hectares': round(df['area_hectares'].sum(), 2),
        'total_yield_tonnes': round(df['yield_tonnes'].sum(), 2),
        'average_yield_per_hectare': round(
            df['yield_tonnes'].sum() / df['area_hectares'].sum(), 2
        )
    }


def get_yield_trend(df: pd.DataFrame, crop_name: Optional[str] = None) -> list[dict]:
    if 'year' not in df.columns:
        return []
    if crop_name:
        df = df[df['crop_name'].str.lower() == crop_name.lower()]
    grouped = df.groupby('year').agg(
        average_yield_tonnes=('yield_tonnes', 'mean'),
        total_yield_tonnes=('yield_tonnes', 'sum'),
        record_count=('yield_tonnes', 'count')
    ).reset_index()
    return grouped.round(2).to_dict(orient='records')
