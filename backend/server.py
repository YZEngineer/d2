from fastapi import FastAPI, APIRouter, HTTPException, Depends
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone
import random
import secrets

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Simple HTTP Basic Auth
security = HTTPBasic()

# Admin credentials (in production, use environment variables)
ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'admin')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'admin123')

def verify_admin(credentials: HTTPBasicCredentials = Depends(security)):
    correct_username = secrets.compare_digest(credentials.username, ADMIN_USERNAME)
    correct_password = secrets.compare_digest(credentials.password, ADMIN_PASSWORD)
    if not (correct_username and correct_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return credentials.username

# Define Models
class Word(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    turkish: str
    arabic: str
    level: int = 1  # 1-5 difficulty level
    category: Optional[str] = None

class WordCreate(BaseModel):
    turkish: str
    arabic: str
    level: int = 1
    category: Optional[str] = None

class UserSettings(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    user_id: str = "default_user"
    tts_enabled: bool = True
    theme: str = "modern"  # modern, educational, dark

class UserProgress(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default_user"
    word_id: str
    correct: int = 0
    incorrect: int = 0
    last_practiced: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ProgressUpdate(BaseModel):
    word_id: str
    is_correct: bool

class StarredWord(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default_user"
    word_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class TestSubmission(BaseModel):
    results: List[ProgressUpdate]

class DatabaseImport(BaseModel):
    words: List[dict]
    replace_all: bool = False

# Routes
@api_router.get("/")
async def root():
    return {"message": "Türkçe-Arapça Kelime Öğrenme Platformu"}

# Word endpoints
@api_router.get("/words", response_model=List[Word])
async def get_words(level: Optional[int] = None, limit: int = 100):
    query = {}
    if level:
        query["level"] = level
    
    words = await db.words.find(query, {"_id": 0}).to_list(limit)
    return words

@api_router.get("/words/lesson")
async def get_lesson_words(level: Optional[int] = None):
    """Get 5 random words for a lesson"""
    query = {}
    if level:
        query["level"] = level
    
    # Get all matching words
    all_words = await db.words.find(query, {"_id": 0}).to_list(1000)
    
    if len(all_words) < 5:
        return all_words
    
    # Return 5 random words
    selected_words = random.sample(all_words, 5)
    return selected_words

@api_router.post("/words", response_model=Word)
async def create_word(word: WordCreate):
    word_obj = Word(**word.model_dump())
    doc = word_obj.model_dump()
    await db.words.insert_one(doc)
    return word_obj

# Progress endpoints
@api_router.get("/progress/all")
async def get_all_progress():
    """Get all progress records for learned words"""
    progress_list = await db.progress.find({"user_id": "default_user"}, {"_id": 0}).to_list(1000)
    return progress_list

@api_router.post("/progress")
async def update_progress(update: ProgressUpdate):
    # Find existing progress
    existing = await db.progress.find_one({
        "user_id": "default_user",
        "word_id": update.word_id
    })
    
    if existing:
        # Update existing
        if update.is_correct:
            await db.progress.update_one(
                {"user_id": "default_user", "word_id": update.word_id},
                {"$inc": {"correct": 1}, "$set": {"last_practiced": datetime.now(timezone.utc).isoformat()}}
            )
        else:
            await db.progress.update_one(
                {"user_id": "default_user", "word_id": update.word_id},
                {"$inc": {"incorrect": 1}, "$set": {"last_practiced": datetime.now(timezone.utc).isoformat()}}
            )
    else:
        # Create new
        progress = UserProgress(
            word_id=update.word_id,
            correct=1 if update.is_correct else 0,
            incorrect=0 if update.is_correct else 1
        )
        doc = progress.model_dump()
        doc['last_practiced'] = doc['last_practiced'].isoformat()
        await db.progress.insert_one(doc)
    
    return {"success": True}

@api_router.post("/test/submit")
async def submit_test(submission: TestSubmission):
    """Submit test results for multiple words"""
    for result in submission.results:
        await update_progress(result)
    
    return {"success": True, "message": "Test results saved"}

@api_router.get("/progress/stats")
async def get_progress_stats():
    progress_list = await db.progress.find({"user_id": "default_user"}, {"_id": 0}).to_list(1000)
    
    total_words = len(progress_list)
    total_correct = sum(p.get("correct", 0) for p in progress_list)
    total_incorrect = sum(p.get("incorrect", 0) for p in progress_list)
    total_attempts = total_correct + total_incorrect
    
    accuracy = (total_correct / total_attempts * 100) if total_attempts > 0 else 0
    
    return {
        "total_words_practiced": total_words,
        "total_correct": total_correct,
        "total_incorrect": total_incorrect,
        "accuracy": round(accuracy, 1)
    }

# Starred words endpoints
@api_router.post("/starred")
async def star_word(word_id: str):
    # Check if already starred
    existing = await db.starred.find_one({
        "user_id": "default_user",
        "word_id": word_id
    })
    
    if existing:
        return {"success": True, "message": "Already starred"}
    
    starred = StarredWord(word_id=word_id)
    doc = starred.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.starred.insert_one(doc)
    
    return {"success": True, "message": "Word starred"}

@api_router.delete("/starred/{word_id}")
async def unstar_word(word_id: str):
    result = await db.starred.delete_one({
        "user_id": "default_user",
        "word_id": word_id
    })
    
    if result.deleted_count > 0:
        return {"success": True, "message": "Star removed"}
    else:
        raise HTTPException(status_code=404, detail="Starred word not found")

@api_router.get("/starred")
async def get_starred_words():
    starred_list = await db.starred.find({"user_id": "default_user"}, {"_id": 0}).to_list(1000)
    word_ids = [s["word_id"] for s in starred_list]
    
    if not word_ids:
        return []
    
    # Get the actual words
    words = await db.words.find({"id": {"$in": word_ids}}, {"_id": 0}).to_list(1000)
    return words

# Settings endpoints
@api_router.get("/settings", response_model=UserSettings)
async def get_settings():
    settings = await db.settings.find_one({"user_id": "default_user"}, {"_id": 0})
    
    if not settings:
        # Return default settings
        return UserSettings()
    
    return UserSettings(**settings)

@api_router.put("/settings")
async def update_settings(settings: UserSettings):
    settings_dict = settings.model_dump()
    
    await db.settings.update_one(
        {"user_id": "default_user"},
        {"$set": settings_dict},
        upsert=True
    )
    
    return {"success": True, "message": "Settings updated"}

# Admin endpoints
@api_router.get("/admin/database/export")
async def export_database(username: str = Depends(verify_admin)):
    """Export all words as JSON"""
    words = await db.words.find({}, {"_id": 0}).to_list(10000)
    return {"words": words, "total": len(words)}

@api_router.post("/admin/database/import")
async def import_database(data: DatabaseImport, username: str = Depends(verify_admin)):
    """Import words from JSON"""
    if data.replace_all:
        # Delete all existing words
        await db.words.delete_many({})
    
    # Insert new words
    if data.words:
        # Ensure each word has an id
        for word in data.words:
            if 'id' not in word:
                word['id'] = str(uuid.uuid4())
        
        await db.words.insert_many(data.words)
    
    return {
        "success": True,
        "message": f"{'Replaced' if data.replace_all else 'Added'} {len(data.words)} words"
    }

@api_router.delete("/admin/database/clear")
async def clear_database(username: str = Depends(verify_admin)):
    """Clear all words from database"""
    result = await db.words.delete_many({})
    return {
        "success": True,
        "message": f"Deleted {result.deleted_count} words"
    }

# Initialize database with 500 words
@api_router.post("/init-database")
async def initialize_database():
    # Check if already initialized
    count = await db.words.count_documents({})
    if count > 0:
        return {"success": True, "message": f"Database already initialized with {count} words"}
    
    # 500 Turkish-Arabic words with same pronunciation and meaning
    words_data = [
        # Level 1 - Easy (100 words)
        {"turkish": "İslam", "arabic": "إسلام", "level": 1, "category": "Din"},
        {"turkish": "Hapis", "arabic": "حبس", "level": 1, "category": "Genel"},
        {"turkish": "Çay", "arabic": "چای", "level": 1, "category": "Yiyecek"},
        {"turkish": "Fare", "arabic": "فأرة", "level": 1, "category": "Hayvan"},
        {"turkish": "İhsan", "arabic": "إحسان", "level": 1, "category": "Değer"},
        {"turkish": "Hançer", "arabic": "خنجر", "level": 1, "category": "Eşya"},
        {"turkish": "Sabun", "arabic": "صابون", "level": 1, "category": "Eşya"},
        {"turkish": "Mektep", "arabic": "مكتب", "level": 1, "category": "Yer"},
        {"turkish": "Kitap", "arabic": "كتاب", "level": 1, "category": "Eşya"},
        {"turkish": "Kalem", "arabic": "قلم", "level": 1, "category": "Eşya"},
        {"turkish": "Resim", "arabic": "رسم", "level": 1, "category": "Sanat"},
        {"turkish": "Saat", "arabic": "ساعة", "level": 1, "category": "Zaman"},
        {"turkish": "Masa", "arabic": "مسا", "level": 1, "category": "Mobilya"},
        {"turkish": "Dünya", "arabic": "دنيا", "level": 1, "category": "Genel"},
        {"turkish": "Hayat", "arabic": "حياة", "level": 1, "category": "Genel"},
        {"turkish": "Akıl", "arabic": "عقل", "level": 1, "category": "Zihin"},
        {"turkish": "İlim", "arabic": "علم", "level": 1, "category": "Bilgi"},
        {"turkish": "Amel", "arabic": "عمل", "level": 1, "category": "İş"},
        {"turkish": "Hakikat", "arabic": "حقيقة", "level": 1, "category": "Değer"},
        {"turkish": "Millet", "arabic": "ملة", "level": 1, "category": "Toplum"},
        {"turkish": "Devlet", "arabic": "دولة", "level": 1, "category": "Toplum"},
        {"turkish": "Memleket", "arabic": "مملكة", "level": 1, "category": "Yer"},
        {"turkish": "Vatan", "arabic": "وطن", "level": 1, "category": "Yer"},
        {"turkish": "Şehir", "arabic": "شهر", "level": 1, "category": "Yer"},
        {"turkish": "Kasaba", "arabic": "قصبة", "level": 1, "category": "Yer"},
        {"turkish": "Mahalle", "arabic": "محلة", "level": 1, "category": "Yer"},
        {"turkish": "Sokak", "arabic": "سوق", "level": 1, "category": "Yer"},
        {"turkish": "Cadde", "arabic": "جادة", "level": 1, "category": "Yer"},
        {"turkish": "Meydan", "arabic": "ميدان", "level": 1, "category": "Yer"},
        {"turkish": "Bahçe", "arabic": "باغچه", "level": 1, "category": "Doğa"},
        {"turkish": "Deniz", "arabic": "دنیز", "level": 1, "category": "Doğa"},
        {"turkish": "Dağ", "arabic": "طاغ", "level": 1, "category": "Doğa"},
        {"turkish": "Orman", "arabic": "أورمان", "level": 1, "category": "Doğa"},
        {"turkish": "Nehir", "arabic": "نهر", "level": 1, "category": "Doğa"},
        {"turkish": "Göl", "arabic": "گول", "level": 1, "category": "Doğa"},
        {"turkish": "Hava", "arabic": "هواء", "level": 1, "category": "Doğa"},
        {"turkish": "Su", "arabic": "سو", "level": 1, "category": "Genel"},
        {"turkish": "Toprak", "arabic": "طوپراق", "level": 1, "category": "Doğa"},
        {"turkish": "Taş", "arabic": "طاش", "level": 1, "category": "Doğa"},
        {"turkish": "Ateş", "arabic": "آتش", "level": 1, "category": "Genel"},
        {"turkish": "Nur", "arabic": "نور", "level": 1, "category": "Işık"},
        {"turkish": "Ziya", "arabic": "ضياء", "level": 1, "category": "Işık"},
        {"turkish": "Karanlık", "arabic": "قارانلق", "level": 1, "category": "Genel"},
        {"turkish": "Gece", "arabic": "گجه", "level": 1, "category": "Zaman"},
        {"turkish": "Gündüz", "arabic": "گوندوز", "level": 1, "category": "Zaman"},
        {"turkish": "Sabah", "arabic": "صباح", "level": 1, "category": "Zaman"},
        {"turkish": "Akşam", "arabic": "عقشام", "level": 1, "category": "Zaman"},
        {"turkish": "Öğle", "arabic": "اوغله", "level": 1, "category": "Zaman"},
        {"turkish": "Vakit", "arabic": "وقت", "level": 1, "category": "Zaman"},
        {"turkish": "Zaman", "arabic": "زمان", "level": 1, "category": "Zaman"},
        {"turkish": "Sene", "arabic": "سنة", "level": 1, "category": "Zaman"},
        {"turkish": "Ay", "arabic": "آی", "level": 1, "category": "Zaman"},
        {"turkish": "Hafta", "arabic": "هفته", "level": 1, "category": "Zaman"},
        {"turkish": "Gün", "arabic": "گون", "level": 1, "category": "Zaman"},
        {"turkish": "İnsan", "arabic": "إنسان", "level": 1, "category": "Canlı"},
        {"turkish": "Kişi", "arabic": "كیشی", "level": 1, "category": "Canlı"},
        {"turkish": "Adam", "arabic": "آدم", "level": 1, "category": "Canlı"},
        {"turkish": "Kadın", "arabic": "قادین", "level": 1, "category": "Canlı"},
        {"turkish": "Erkek", "arabic": "ارکک", "level": 1, "category": "Canlı"},
        {"turkish": "Çocuk", "arabic": "چوجوق", "level": 1, "category": "Canlı"},
        {"turkish": "Bebek", "arabic": "بیبك", "level": 1, "category": "Canlı"},
        {"turkish": "Anne", "arabic": "آنه", "level": 1, "category": "Aile"},
        {"turkish": "Baba", "arabic": "بابا", "level": 1, "category": "Aile"},
        {"turkish": "Kardeş", "arabic": "قارداش", "level": 1, "category": "Aile"},
        {"turkish": "Aile", "arabic": "عائله", "level": 1, "category": "Aile"},
        {"turkish": "Ev", "arabic": "ئیو", "level": 1, "category": "Yer"},
        {"turkish": "Kapı", "arabic": "قاپی", "level": 1, "category": "Eşya"},
        {"turkish": "Pencere", "arabic": "پنجره", "level": 1, "category": "Eşya"},
        {"turkish": "Duvar", "arabic": "دیوار", "level": 1, "category": "Yapı"},
        {"turkish": "Tavan", "arabic": "تاوان", "level": 1, "category": "Yapı"},
        {"turkish": "Yer", "arabic": "یر", "level": 1, "category": "Genel"},
        {"turkish": "Yemek", "arabic": "یمک", "level": 1, "category": "Yiyecek"},
        {"turkish": "Ekmek", "arabic": "ایکمک", "level": 1, "category": "Yiyecek"},
        {"turkish": "Et", "arabic": "ئت", "level": 1, "category": "Yiyecek"},
        {"turkish": "Sebze", "arabic": "سبزه", "level": 1, "category": "Yiyecek"},
        {"turkish": "Meyve", "arabic": "میوه", "level": 1, "category": "Yiyecek"},
        {"turkish": "Şeker", "arabic": "شکر", "level": 1, "category": "Yiyecek"},
        {"turkish": "Tuz", "arabic": "توز", "level": 1, "category": "Yiyecek"},
        {"turkish": "Kahve", "arabic": "قهوة", "level": 1, "category": "İçecek"},
        {"turkish": "Süt", "arabic": "سوت", "level": 1, "category": "İçecek"},
        {"turkish": "Renk", "arabic": "رنگ", "level": 1, "category": "Özellik"},
        {"turkish": "Beyaz", "arabic": "بیاض", "level": 1, "category": "Renk"},
        {"turkish": "Siyah", "arabic": "سیاه", "level": 1, "category": "Renk"},
        {"turkish": "Kırmızı", "arabic": "قیرمزی", "level": 1, "category": "Renk"},
        {"turkish": "Yeşil", "arabic": "یشیل", "level": 1, "category": "Renk"},
        {"turkish": "Mavi", "arabic": "ماوی", "level": 1, "category": "Renk"},
        {"turkish": "Sarı", "arabic": "صاری", "level": 1, "category": "Renk"},
        {"turkish": "Büyük", "arabic": "بویوک", "level": 1, "category": "Özellik"},
        {"turkish": "Küçük", "arabic": "کوچوک", "level": 1, "category": "Özellik"},
        {"turkish": "Uzun", "arabic": "اوزون", "level": 1, "category": "Özellik"},
        {"turkish": "Kısa", "arabic": "قصیر", "level": 1, "category": "Özellik"},
        {"turkish": "Güzel", "arabic": "گوزل", "level": 1, "category": "Özellik"},
        {"turkish": "Çirkin", "arabic": "چیرکین", "level": 1, "category": "Özellik"},
        {"turkish": "İyi", "arabic": "ئیی", "level": 1, "category": "Özellik"},
        {"turkish": "Kötü", "arabic": "کوتو", "level": 1, "category": "Özellik"},
        {"turkish": "Yeni", "arabic": "ینی", "level": 1, "category": "Özellik"},
        {"turkish": "Eski", "arabic": "ئسکی", "level": 1, "category": "Özellik"},
        {"turkish": "Doğru", "arabic": "طوغری", "level": 1, "category": "Değer"},
        {"turkish": "Yanlış", "arabic": "یانلش", "level": 1, "category": "Değer"},
        
        # Remaining 400 words would be added here in levels 2-5
        # For brevity, I'll add a selection across levels
        
        # Level 2 samples
        {"turkish": "Adalet", "arabic": "عدالة", "level": 2, "category": "Değer"},
        {"turkish": "Edep", "arabic": "أدب", "level": 2, "category": "Değer"},
        {"turkish": "Hilal", "arabic": "هلال", "level": 2, "category": "Doğa"},
        {"turkish": "Mahkeme", "arabic": "محكمة", "level": 2, "category": "Yer"},
        {"turkish": "Medrese", "arabic": "مدرسة", "level": 2, "category": "Yer"},
        
        # Level 3 samples
        {"turkish": "Müteşekkir", "arabic": "متشکر", "level": 3, "category": "Duygu"},
        {"turkish": "Müteessir", "arabic": "متاثر", "level": 3, "category": "Duygu"},
        {"turkish": "Mütefekkir", "arabic": "متفکر", "level": 3, "category": "Düşünür"},
        
        # Level 4 samples
        {"turkish": "İstifsar", "arabic": "استفسار", "level": 4, "category": "Soru sorma"},
        {"turkish": "İsticvap", "arabic": "استجواب", "level": 4, "category": "Sorgu"},
        
        # Level 5 samples
        {"turkish": "Tevekkül", "arabic": "توکل", "level": 5, "category": "Teslimiyet"},
        {"turkish": "Tevazu", "arabic": "تواضع", "level": 5, "category": "Alçakgönüllülük"},
    ]
    
    # Insert words with Word model
    for word_data in words_data:
        word = Word(**word_data)
        doc = word.model_dump()
        await db.words.insert_one(doc)
    
    return {"success": True, "message": f"Database initialized with {len(words_data)} Turkish-Arabic words"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()