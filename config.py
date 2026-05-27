from datetime import timedelta
import os
 
# JWT settings
SECRET_KEY = os.getenv("SECRET_KEY", "fallback-for-local-dev-only")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES")
ACCESS_TOKEN_EXPIRE = timedelta(minutes=int(ACCESS_TOKEN_EXPIRE_MINUTES))
MODEL_PATH = os.getenv('MODEL_PATH', 'saved_model/predictor.pkl')


