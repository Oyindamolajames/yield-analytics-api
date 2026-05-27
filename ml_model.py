import os
import io
import joblib
import pandas as pd
from datetime import datetime
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, mean_absolute_error
from config import MODEL_PATH
 
class YieldPredictor:
 
    def __init__(self):
        self.model = None
        self.encoders = {}
        self.is_trained = False
        self.training_stats = {}
 
    def load_from_disk(self):
        if os.path.exists(MODEL_PATH):
            try:
                saved = joblib.load(MODEL_PATH)
                self.model = saved['model']
                self.encoders = saved['encoders']
                self.training_stats = saved['training_stats']
                self.is_trained = True
                print(f'Model loaded from {MODEL_PATH}')
            except Exception as e:
                print(f'Could not load model: {e}')
        else:
            print(f'No model at {MODEL_PATH}. Train with POST /model/train')
 
    def save_to_disk(self):
        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        joblib.dump({
            'model': self.model,
            'encoders': self.encoders,
            'training_stats': self.training_stats
        }, MODEL_PATH)
        print(f'Model saved to {MODEL_PATH}')
 
    def _encode_categoricals(self, df, fit=False):
        df = df.copy()
        for col in ['crop_name', 'region', 'season']:
            if fit:
                le = LabelEncoder()
                df[col] = le.fit_transform(df[col])
                self.encoders[col] = le
            else:
                le = self.encoders[col]
                df[col] = df[col].apply(
                    lambda x: le.transform([x])[0]
                    if x in le.classes_ else -1
                )
        return df
 
    def train(self, file_bytes: bytes, trained_by: str = 'system') -> dict:
        df = pd.read_csv(io.BytesIO(file_bytes))
        for col in ['crop_name', 'region', 'season']:
            df[col] = df[col].str.strip().str.title()
        df = df.dropna(subset=['yield_tonnes'])
        feature_cols = [
            'crop_name', 'region', 'season', 'area_hectares',
            'rainfall_mm', 'temperature_celsius', 'fertilizer_kg_per_ha'
        ]
        X = df[feature_cols].copy()
        y = df['yield_tonnes']
        X = self._encode_categoricals(X, fit=True)
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )
        self.model = LinearRegression()
        self.model.fit(X_train, y_train)
        self.is_trained = True
        y_pred = self.model.predict(X_test)
        self.training_stats = {
            'rows_used': len(df),
            'r2_score': round(r2_score(y_test, y_pred), 3),
            'mean_absolute_error_tonnes': round(
                mean_absolute_error(y_test, y_pred), 3),
            'features': feature_cols,
            'trained_by': trained_by,
            'trained_at': datetime.now().isoformat()
        }
        self.save_to_disk()
        return self.training_stats
 
    def predict(self, input_data: dict) -> dict:
        if not self.is_trained:
            raise ValueError('Model not trained.')
        df = pd.DataFrame([{
            'crop_name': input_data['crop_name'].strip().title(),
            'region': input_data['region'].strip().title(),
            'season': input_data['season'].strip().title(),
            'area_hectares': input_data['area_hectares'],
            'rainfall_mm': input_data['rainfall_mm'],
            'temperature_celsius': input_data['temperature_celsius'],
            'fertilizer_kg_per_ha': input_data['fertilizer_kg_per_ha']
        }])
        df_encoded = self._encode_categoricals(df, fit=False)
        prediction = self.model.predict(df_encoded)[0]
        area = input_data['area_hectares']
        r2 = self.training_stats.get('r2_score', 0)
        confidence = 'high' if r2 > 0.8 else 'medium' if r2 > 0.5 else 'low'
        return {
            'crop_name': input_data['crop_name'],
            'predicted_yield_tonnes': round(float(prediction), 2),
            'predicted_yield_per_hectare': round(float(prediction / area), 2),
            'confidence': confidence,
            'trained_at': self.training_stats.get('trained_at'),
            'trained_by': self.training_stats.get('trained_by'),
        }
 
    def get_model_info(self) -> dict:
        if not self.is_trained:
            return {'status': 'untrained', 'message': 'No model trained yet'}
        return {
            'status': 'trained',
            'model_path': MODEL_PATH,
            'training_stats': self.training_stats
        }
 
predictor = YieldPredictor()