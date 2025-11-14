from fastapi import FastAPI, APIRouter, HTTPException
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
        {"turkish": "Deniz", "arabic": "دنيز", "level": 1, "category": "Doğa"},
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
        {"turkish": "Bebek", "arabic": "بيبك", "level": 1, "category": "Canlı"},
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
        
        # Level 2 - Medium (100 words)
        {"turkish": "Adalet", "arabic": "عدالة", "level": 2, "category": "Değer"},
        {"turkish": "Edep", "arabic": "أدب", "level": 2, "category": "Değer"},
        {"turkish": "Hilal", "arabic": "هلال", "level": 2, "category": "Doğa"},
        {"turkish": "Mahkeme", "arabic": "محكمة", "level": 2, "category": "Yer"},
        {"turkish": "Medrese", "arabic": "مدرسة", "level": 2, "category": "Yer"},
        {"turkish": "Minare", "arabic": "منارة", "level": 2, "category": "Yapı"},
        {"turkish": "Cami", "arabic": "جامع", "level": 2, "category": "Yer"},
        {"turkish": "Mescit", "arabic": "مسجد", "level": 2, "category": "Yer"},
        {"turkish": "Namaz", "arabic": "نماز", "level": 2, "category": "İbadet"},
        {"turkish": "Dua", "arabic": "دعاء", "level": 2, "category": "İbadet"},
        {"turkish": "Zikir", "arabic": "ذكر", "level": 2, "category": "İbadet"},
        {"turkish": "Tesbih", "arabic": "تسبيح", "level": 2, "category": "Eşya"},
        {"turkish": "Kuran", "arabic": "قرآن", "level": 2, "category": "Kitap"},
        {"turkish": "Ayet", "arabic": "آية", "level": 2, "category": "Din"},
        {"turkish": "Sure", "arabic": "سورة", "level": 2, "category": "Din"},
        {"turkish": "Hadis", "arabic": "حديث", "level": 2, "category": "Din"},
        {"turkish": "İman", "arabic": "إيمان", "level": 2, "category": "İnanç"},
        {"turkish": "Küfür", "arabic": "كفر", "level": 2, "category": "İnanç"},
        {"turkish": "Cennet", "arabic": "جنة", "level": 2, "category": "Din"},
        {"turkish": "Cehennem", "arabic": "جهنم", "level": 2, "category": "Din"},
        {"turkish": "Melek", "arabic": "ملك", "level": 2, "category": "Din"},
        {"turkish": "Şeytan", "arabic": "شيطان", "level": 2, "category": "Din"},
        {"turkish": "Ruh", "arabic": "روح", "level": 2, "category": "Metafizik"},
        {"turkish": "Nefis", "arabic": "نفس", "level": 2, "category": "Metafizik"},
        {"turkish": "Kalp", "arabic": "قلب", "level": 2, "category": "Organ"},
        {"turkish": "Akıl", "arabic": "عقل", "level": 2, "category": "Zihin"},
        {"turkish": "Fikir", "arabic": "فكر", "level": 2, "category": "Zihin"},
        {"turkish": "Hayâl", "arabic": "خيال", "level": 2, "category": "Zihin"},
        {"turkish": "Hafıza", "arabic": "حافظة", "level": 2, "category": "Zihin"},
        {"turkish": "İrade", "arabic": "إرادة", "level": 2, "category": "Zihin"},
        {"turkish": "Şuur", "arabic": "شعور", "level": 2, "category": "Zihin"},
        {"turkish": "Hüküm", "arabic": "حكم", "level": 2, "category": "Hukuk"},
        {"turkish": "Kanun", "arabic": "قانون", "level": 2, "category": "Hukuk"},
        {"turkish": "Nizam", "arabic": "نظام", "level": 2, "category": "Düzen"},
        {"turkish": "Usul", "arabic": "أصول", "level": 2, "category": "Yöntem"},
        {"turkish": "Kaide", "arabic": "قاعدة", "level": 2, "category": "Kural"},
        {"turkish": "Şart", "arabic": "شرط", "level": 2, "category": "Koşul"},
        {"turkish": "Sebep", "arabic": "سبب", "level": 2, "category": "Neden"},
        {"turkish": "Netice", "arabic": "نتيجة", "level": 2, "category": "Sonuç"},
        {"turkish": "Fayda", "arabic": "فائدة", "level": 2, "category": "Yarar"},
        {"turkish": "Zarar", "arabic": "ضرر", "level": 2, "category": "Zarar"},
        {"turkish": "Hayır", "arabic": "خير", "level": 2, "category": "Değer"},
        {"turkish": "Şer", "arabic": "شر", "level": 2, "category": "Değer"},
        {"turkish": "Saadet", "arabic": "سعادة", "level": 2, "category": "Duygu"},
        {"turkish": "Bedbaht", "arabic": "بدبخت", "level": 2, "category": "Duygu"},
        {"turkish": "Mesut", "arabic": "مسعود", "level": 2, "category": "Duygu"},
        {"turkish": "Mahzun", "arabic": "محزون", "level": 2, "category": "Duygu"},
        {"turkish": "Sevinç", "arabic": "سوینج", "level": 2, "category": "Duygu"},
        {"turkish": "Keder", "arabic": "قدر", "level": 2, "category": "Duygu"},
        {"turkish": "Aşk", "arabic": "عشق", "level": 2, "category": "Duygu"},
        {"turkish": "Nefret", "arabic": "نفرت", "level": 2, "category": "Duygu"},
        {"turkish": "Ümit", "arabic": "أمید", "level": 2, "category": "Duygu"},
        {"turkish": "Korku", "arabic": "قورقو", "level": 2, "category": "Duygu"},
        {"turkish": "Cesaret", "arabic": "جسارت", "level": 2, "category": "Özellik"},
        {"turkish": "Korkaklık", "arabic": "قورقاقلق", "level": 2, "category": "Özellik"},
        {"turkish": "Sabır", "arabic": "صبر", "level": 2, "category": "Özellik"},
        {"turkish": "Şükür", "arabic": "شكر", "level": 2, "category": "Değer"},
        {"turkish": "Hikmet", "arabic": "حكمة", "level": 2, "category": "Bilgelik"},
        {"turkish": "Marifet", "arabic": "معرفة", "level": 2, "category": "Bilgi"},
        {"turkish": "Cehalet", "arabic": "جهالة", "level": 2, "category": "Bilgi"},
        {"turkish": "Hak", "arabic": "حق", "level": 2, "category": "Değer"},
        {"turkish": "Batıl", "arabic": "باطل", "level": 2, "category": "Değer"},
        {"turkish": "Sadakat", "arabic": "صداقة", "level": 2, "category": "Değer"},
        {"turkish": "Hıyanet", "arabic": "خيانة", "level": 2, "category": "Değer"},
        {"turkish": "Emanet", "arabic": "أمانة", "level": 2, "category": "Değer"},
        {"turkish": "Hile", "arabic": "حیله", "level": 2, "category": "Değer"},
        {"turkish": "İkram", "arabic": "إكرام", "level": 2, "category": "Davranış"},
        {"turkish": "İhanet", "arabic": "إهانة", "level": 2, "category": "Davranış"},
        {"turkish": "Hürmet", "arabic": "حرمة", "level": 2, "category": "Davranış"},
        {"turkish": "Hakaret", "arabic": "حقارة", "level": 2, "category": "Davranış"},
        {"turkish": "Sohbet", "arabic": "صحبة", "level": 2, "category": "Sosyal"},
        {"turkish": "Ziyaret", "arabic": "زيارة", "level": 2, "category": "Sosyal"},
        {"turkish": "Davet", "arabic": "دعوة", "level": 2, "category": "Sosyal"},
        {"turkish": "İcabet", "arabic": "إجابة", "level": 2, "category": "Yanıt"},
        {"turkish": "Cevap", "arabic": "جواب", "level": 2, "category": "Yanıt"},
        {"turkish": "Sual", "arabic": "سؤال", "level": 2, "category": "Soru"},
        {"turkish": "İzah", "arabic": "إیضاح", "level": 2, "category": "Açıklama"},
        {"turkish": "Beyan", "arabic": "بيان", "level": 2, "category": "Açıklama"},
        {"turkish": "Söz", "arabic": "سوز", "level": 2, "category": "Konuşma"},
        {"turkish": "Kelam", "arabic": "كلام", "level": 2, "category": "Konuşma"},
        {"turkish": "Lisan", "arabic": "لسان", "level": 2, "category": "Dil"},
        {"turkish": "Lafız", "arabic": "لفظ", "level": 2, "category": "Sözcük"},
        {"turkish": "Mana", "arabic": "معنى", "level": 2, "category": "Anlam"},
        {"turkish": "Meal", "arabic": "میعال", "level": 2, "category": "Anlam"},
        {"turkish": "Tefsir", "arabic": "تفسير", "level": 2, "category": "Yorum"},
        {"turkish": "Şerh", "arabic": "شرح", "level": 2, "category": "Açıklama"},
        {"turkish": "Tercüme", "arabic": "ترجمة", "level": 2, "category": "Çeviri"},
        {"turkish": "İbare", "arabic": "عبارة", "level": 2, "category": "İfade"},
        {"turkish": "Tabir", "arabic": "تعبير", "level": 2, "category": "İfade"},
        {"turkish": "İfade", "arabic": "إفادة", "level": 2, "category": "Anlatım"},
        {"turkish": "Haber", "arabic": "خبر", "level": 2, "category": "Bilgi"},
        {"turkish": "Rivayet", "arabic": "رواية", "level": 2, "category": "Hikaye"},
        {"turkish": "Hikaye", "arabic": "حكاية", "level": 2, "category": "Anlatı"},
        {"turkish": "Kıssa", "arabic": "قصة", "level": 2, "category": "Öykü"},
        {"turkish": "Masal", "arabic": "مسال", "level": 2, "category": "Öykü"},
        {"turkish": "Efsane", "arabic": "افسانه", "level": 2, "category": "Öykü"},
        {"turkish": "Şair", "arabic": "شاعر", "level": 2, "category": "Sanat"},
        {"turkish": "Şiir", "arabic": "شعر", "level": 2, "category": "Sanat"},
        {"turkish": "Nazım", "arabic": "نظم", "level": 2, "category": "Sanat"},
        {"turkish": "Nesir", "arabic": "نثر", "level": 2, "category": "Sanat"},
        
        # Level 3 - Advanced (100 words)
        {"turkish": "Müteşekkir", "arabic": "متشکر", "level": 3, "category": "Duygu"},
        {"turkish": "Müteessir", "arabic": "متاثر", "level": 3, "category": "Duygu"},
        {"turkish": "Mütefekkir", "arabic": "متفکر", "level": 3, "category": "Düşünür"},
        {"turkish": "Mütefekkih", "arabic": "متفقه", "level": 3, "category": "Bilgin"},
        {"turkish": "Müctehid", "arabic": "مجتهد", "level": 3, "category": "Alim"},
        {"turkish": "Müderris", "arabic": "مدرس", "level": 3, "category": "Öğretmen"},
        {"turkish": "Mürid", "arabic": "مرید", "level": 3, "category": "Talip"},
        {"turkish": "Murşid", "arabic": "مرشد", "level": 3, "category": "Rehber"},
        {"turkish": "Mümin", "arabic": "مؤمن", "level": 3, "category": "İnançlı"},
        {"turkish": "Kafir", "arabic": "كافر", "level": 3, "category": "İnançsız"},
        {"turkish": "Müslüman", "arabic": "مسلم", "level": 3, "category": "Din"},
        {"turkish": "Müşrik", "arabic": "مشرك", "level": 3, "category": "Din"},
        {"turkish": "Münafık", "arabic": "منافق", "level": 3, "category": "Karakter"},
        {"turkish": "Sadık", "arabic": "صادق", "level": 3, "category": "Karakter"},
        {"turkish": "Yalancı", "arabic": "یالانجی", "level": 3, "category": "Karakter"},
        {"turkish": "Hain", "arabic": "خائن", "level": 3, "category": "Karakter"},
        {"turkish": "Emin", "arabic": "أمین", "level": 3, "category": "Güvenilir"},
        {"turkish": "Hakim", "arabic": "حاكم", "level": 3, "category": "Yönetici"},
        {"turkish": "Mahkum", "arabic": "محكوم", "level": 3, "category": "Hükümlü"},
        {"turkish": "Zalim", "arabic": "ظالم", "level": 3, "category": "Karakter"},
        {"turkish": "Mazlum", "arabic": "مظلوم", "level": 3, "category": "Mağdur"},
        {"turkish": "Adil", "arabic": "عادل", "level": 3, "category": "Karakter"},
        {"turkish": "Rahim", "arabic": "رحیم", "level": 3, "category": "Merhametli"},
        {"turkish": "Kerim", "arabic": "كريم", "level": 3, "category": "Cömert"},
        {"turkish": "Bahil", "arabic": "بخیل", "level": 3, "category": "Cimri"},
        {"turkish": "Cömert", "arabic": "جومرت", "level": 3, "category": "Özellik"},
        {"turkish": "Hakir", "arabic": "حقیر", "level": 3, "category": "Aşağı"},
        {"turkish": "Azim", "arabic": "عظیم", "level": 3, "category": "Büyük"},
        {"turkish": "Alim", "arabic": "عالم", "level": 3, "category": "Bilgin"},
        {"turkish": "Cahil", "arabic": "جاهل", "level": 3, "category": "Bilgisiz"},
        {"turkish": "Hakim", "arabic": "حكیم", "level": 3, "category": "Bilge"},
        {"turkish": "Safih", "arabic": "سفیه", "level": 3, "category": "Ahmak"},
        {"turkish": "Latif", "arabic": "لطیف", "level": 3, "category": "İnce"},
        {"turkish": "Kesif", "arabic": "كثیف", "level": 3, "category": "Kalın"},
        {"turkish": "Nazik", "arabic": "ناذك", "level": 3, "category": "Kibar"},
        {"turkish": "Kaba", "arabic": "قابا", "level": 3, "category": "Nezaketsiz"},
        {"turkish": "Mahir", "arabic": "ماهر", "level": 3, "category": "Usta"},
        {"turkish": "Aciz", "arabic": "عاجز", "level": 3, "category": "Güçsüz"},
        {"turkish": "Kadir", "arabic": "قادر", "level": 3, "category": "Güçlü"},
        {"turkish": "Kavi", "arabic": "قوی", "level": 3, "category": "Kuvvetli"},
        {"turkish": "Zaif", "arabic": "ضعیف", "level": 3, "category": "Zayıf"},
        {"turkish": "Sağlam", "arabic": "صاغلام", "level": 3, "category": "Sağlıklı"},
        {"turkish": "Mariz", "arabic": "مریض", "level": 3, "category": "Hasta"},
        {"turkish": "Sahih", "arabic": "صحیح", "level": 3, "category": "Doğru"},
        {"turkish": "Sakım", "arabic": "سقیم", "level": 3, "category": "Hatalı"},
        {"turkish": "Fasih", "arabic": "فصیح", "level": 3, "category": "Akıcı"},
        {"turkish": "Beliğ", "arabic": "بلیغ", "level": 3, "category": "Etkili"},
        {"turkish": "Münşi", "arabic": "منشی", "level": 3, "category": "Katip"},
        {"turkish": "Hatip", "arabic": "خطیب", "level": 3, "category": "Konuşmacı"},
        {"turkish": "Müfessir", "arabic": "مفسر", "level": 3, "category": "Yorumcu"},
        {"turkish": "Mütercim", "arabic": "مترجم", "level": 3, "category": "Çevirmen"},
        {"turkish": "Muharrir", "arabic": "محرر", "level": 3, "category": "Yazar"},
        {"turkish": "Müellif", "arabic": "مؤلف", "level": 3, "category": "Yazar"},
        {"turkish": "Musannif", "arabic": "مصنف", "level": 3, "category": "Derleyen"},
        {"turkish": "Nakil", "arabic": "ناقل", "level": 3, "category": "Aktaran"},
        {"turkish": "Ravi", "arabic": "راوی", "level": 3, "category": "Rivayet eden"},
        {"turkish": "Şahit", "arabic": "شاهد", "level": 3, "category": "Tanık"},
        {"turkish": "Gaip", "arabic": "غائب", "level": 3, "category": "Yok"},
        {"turkish": "Hazır", "arabic": "حاضر", "level": 3, "category": "Var"},
        {"turkish": "Mevcud", "arabic": "موجود", "level": 3, "category": "Mevcut"},
        {"turkish": "Madum", "arabic": "معدوم", "level": 3, "category": "Yok"},
        {"turkish": "Kadim", "arabic": "قدیم", "level": 3, "category": "Eski"},
        {"turkish": "Hadis", "arabic": "حادث", "level": 3, "category": "Yeni"},
        {"turkish": "Ezelî", "arabic": "أزلی", "level": 3, "category": "Öncesiz"},
        {"turkish": "Ebedi", "arabic": "أبدی", "level": 3, "category": "Sonsuz"},
        {"turkish": "Fani", "arabic": "فانی", "level": 3, "category": "Ölümlü"},
        {"turkish": "Baki", "arabic": "باقی", "level": 3, "category": "Kalıcı"},
        {"turkish": "Daimi", "arabic": "دائم", "level": 3, "category": "Sürekli"},
        {"turkish": "Muvakkat", "arabic": "موقت", "level": 3, "category": "Geçici"},
        {"turkish": "Daimî", "arabic": "دائمی", "level": 3, "category": "Sürekli"},
        {"turkish": "Müstakim", "arabic": "مستقیم", "level": 3, "category": "Doğru"},
        {"turkish": "Münharif", "arabic": "منحرف", "level": 3, "category": "Sapkın"},
        {"turkish": "Münkesir", "arabic": "منکسر", "level": 3, "category": "Kırık"},
        {"turkish": "Müteşettit", "arabic": "متشتت", "level": 3, "category": "Dağınık"},
        {"turkish": "Müttefik", "arabic": "متفق", "level": 3, "category": "Uyuşan"},
        {"turkish": "Muhtelif", "arabic": "مختلف", "level": 3, "category": "Farklı"},
        {"turkish": "Müteaddit", "arabic": "متعدد", "level": 3, "category": "Çeşitli"},
        {"turkish": "Vahid", "arabic": "واحد", "level": 3, "category": "Tek"},
        {"turkish": "Mütenevvi", "arabic": "متنوع", "level": 3, "category": "Çeşitli"},
        {"turkish": "Umumî", "arabic": "عمومی", "level": 3, "category": "Genel"},
        {"turkish": "Hususî", "arabic": "خصوصی", "level": 3, "category": "Özel"},
        {"turkish": "Âmm", "arabic": "عام", "level": 3, "category": "Genel"},
        {"turkish": "Hâs", "arabic": "خاص", "level": 3, "category": "Özel"},
        {"turkish": "Mutlak", "arabic": "مطلق", "level": 3, "category": "Sınırsız"},
        {"turkish": "Mukayyet", "arabic": "مقید", "level": 3, "category": "Sınırlı"},
        {"turkish": "Müşterek", "arabic": "مشترک", "level": 3, "category": "Ortak"},
        {"turkish": "Müstakil", "arabic": "مستقل", "level": 3, "category": "Bağımsız"},
        {"turkish": "Merbut", "arabic": "مربوط", "level": 3, "category": "Bağlı"},
        {"turkish": "Münasip", "arabic": "مناسب", "level": 3, "category": "Uygun"},
        {"turkish": "Münafî", "arabic": "منافی", "level": 3, "category": "Aykırı"},
        {"turkish": "Muvafık", "arabic": "موافق", "level": 3, "category": "Uygun"},
        {"turkish": "Muhalif", "arabic": "مخالف", "level": 3, "category": "Karşıt"},
        {"turkish": "Mutabık", "arabic": "مطابق", "level": 3, "category": "Uyuşan"},
        {"turkish": "Muarız", "arabic": "معارض", "level": 3, "category": "Karşı çıkan"},
        {"turkish": "Müzahir", "arabic": "مظاهر", "level": 3, "category": "Destekleyen"},
        
        # Level 4 - Expert (100 words)
        {"turkish": "İstifsar", "arabic": "استفسار", "level": 4, "category": "Soru sorma"},
        {"turkish": "İsticvap", "arabic": "استجواب", "level": 4, "category": "Sorgu"},
        {"turkish": "İstihbar", "arabic": "استخبار", "level": 4, "category": "İstihbarat"},
        {"turkish": "İstihsal", "arabic": "استحصال", "level": 4, "category": "Elde etme"},
        {"turkish": "İstihlak", "arabic": "استهلاك", "level": 4, "category": "Tüketim"},
        {"turkish": "İstihrac", "arabic": "استخراج", "level": 4, "category": "Çıkarma"},
        {"turkish": "İstihdam", "arabic": "استخدام", "level": 4, "category": "İstihdam"},
        {"turkish": "İstikamet", "arabic": "استقامة", "level": 4, "category": "Doğruluk"},
        {"turkish": "İstikbal", "arabic": "استقبال", "level": 4, "category": "Gelecek"},
        {"turkish": "İstimlak", "arabic": "استملاك", "level": 4, "category": "Kamulaştırma"},
        {"turkish": "İstimdat", "arabic": "استمداد", "level": 4, "category": "Yardım isteme"},
        {"turkish": "İstimrar", "arabic": "استمرار", "level": 4, "category": "Devam"},
        {"turkish": "İstintak", "arabic": "استنطاق", "level": 4, "category": "Sorgulama"},
        {"turkish": "İstinbat", "arabic": "استنباط", "level": 4, "category": "Çıkarım"},
        {"turkish": "İstişare", "arabic": "استشارة", "level": 4, "category": "Danışma"},
        {"turkish": "İştiyak", "arabic": "اشتیاق", "level": 4, "category": "Özlem"},
        {"turkish": "İstiğfar", "arabic": "استغفار", "level": 4, "category": "Bağışlanma dileme"},
        {"turkish": "İstiğna", "arabic": "استغناء", "level": 4, "category": "Müstağnilik"},
        {"turkish": "İstiğrak", "arabic": "استغراق", "level": 4, "category": "Dalma"},
        {"turkish": "İstifade", "arabic": "استفادة", "level": 4, "category": "Yararlanma"},
        {"turkish": "İstihlâf", "arabic": "استخلاف", "level": 4, "category": "Halife yapma"},
        {"turkish": "Müstehzi", "arabic": "مستهزئ", "level": 4, "category": "Alay eden"},
        {"turkish": "Müstehcen", "arabic": "مستهجن", "level": 4, "category": "Çirkin"},
        {"turkish": "Müstenit", "arabic": "مستند", "level": 4, "category": "Dayanan"},
        {"turkish": "Müstebit", "arabic": "مستبد", "level": 4, "category": "Zorba"},
        {"turkish": "Müstevli", "arabic": "مستولی", "level": 4, "category": "Egemen"},
        {"turkish": "Müstemleke", "arabic": "مستملکة", "level": 4, "category": "Sömürge"},
        {"turkish": "Müstesna", "arabic": "مستثنى", "level": 4, "category": "İstisna"},
        {"turkish": "Müstehak", "arabic": "مستحق", "level": 4, "category": "Hak eden"},
        {"turkish": "Müstear", "arabic": "مستعار", "level": 4, "category": "Ödünç"},
        {"turkish": "Müstağni", "arabic": "مستغنی", "level": 4, "category": "İhtiyaçsız"},
        {"turkish": "Müşkülat", "arabic": "مشکلات", "level": 4, "category": "Zorluklar"},
        {"turkish": "Müşahede", "arabic": "مشاهدة", "level": 4, "category": "Gözlem"},
        {"turkish": "Müşavere", "arabic": "مشاورة", "level": 4, "category": "Danışma"},
        {"turkish": "Müşareket", "arabic": "مشارکة", "level": 4, "category": "Ortaklık"},
        {"turkish": "Mütalaâ", "arabic": "مطالعة", "level": 4, "category": "İnceleme"},
        {"turkish": "Mütabakat", "arabic": "مطابقة", "level": 4, "category": "Uyum"},
        {"turkish": "Mütehavvil", "arabic": "متحول", "level": 4, "category": "Değişken"},
        {"turkish": "Mütecessis", "arabic": "متجسس", "level": 4, "category": "Meraklı"},
        {"turkish": "Mütehassıs", "arabic": "متخصص", "level": 4, "category": "Uzman"},
        {"turkish": "Mütereddit", "arabic": "متردد", "level": 4, "category": "Tereddütlü"},
        {"turkish": "Müterakim", "arabic": "متراکم", "level": 4, "category": "Birikmiş"},
        {"turkish": "Müteselsil", "arabic": "متسلسل", "level": 4, "category": "Zincirleme"},
        {"turkish": "Mütesavvi", "arabic": "متساوی", "level": 4, "category": "Eşit"},
        {"turkish": "Mütenasip", "arabic": "متناسب", "level": 4, "category": "Orantılı"},
        {"turkish": "Mütenakız", "arabic": "متناقض", "level": 4, "category": "Çelişkili"},
        {"turkish": "Mütehavvif", "arabic": "متخوف", "level": 4, "category": "Korkulu"},
        {"turkish": "Mütevahhiş", "arabic": "متوحش", "level": 4, "category": "Vahşi"},
        {"turkish": "Mütevazi", "arabic": "متواضع", "level": 4, "category": "Alçakgönüllü"},
        {"turkish": "Mütevatir", "arabic": "متواتر", "level": 4, "category": "Ardarda"},
        {"turkish": "Müteveccih", "arabic": "متوجه", "level": 4, "category": "Yönelen"},
        {"turkish": "Müteveffa", "arabic": "متوفى", "level": 4, "category": "Vefat eden"},
        {"turkish": "Münferit", "arabic": "منفرد", "level": 4, "category": "Tek"},
        {"turkish": "Münhasır", "arabic": "منحصر", "level": 4, "category": "Sınırlı"},
        {"turkish": "Münkatı", "arabic": "منقطع", "level": 4, "category": "Kesilmiş"},
        {"turkish": "Münkeşif", "arabic": "منکشف", "level": 4, "category": "Açığa çıkmış"},
        {"turkish": "Münzevi", "arabic": "منزوی", "level": 4, "category": "İnzivaya çekilmiş"},
        {"turkish": "Mücerret", "arabic": "مجرد", "level": 4, "category": "Soyut"},
        {"turkish": "Mücevher", "arabic": "مجوهر", "level": 4, "category": "Mücevher"},
        {"turkish": "Mücahit", "arabic": "مجاهد", "level": 4, "category": "Savaşçı"},
        {"turkish": "Mücazat", "arabic": "مجازاة", "level": 4, "category": "Cezalandırma"},
        {"turkish": "Mücavir", "arabic": "مجاور", "level": 4, "category": "Komşu"},
        {"turkish": "Mülahaza", "arabic": "ملاحظة", "level": 4, "category": "Düşünce"},
        {"turkish": "Mülazemet", "arabic": "ملازمة", "level": 4, "category": "Beraberlik"},
        {"turkish": "Mülayemet", "arabic": "ملائمة", "level": 4, "category": "Yumuşaklık"},
        {"turkish": "Mükafat", "arabic": "مکافاة", "level": 4, "category": "Ödül"},
        {"turkish": "Mükellef", "arabic": "مکلف", "level": 4, "category": "Yükümlü"},
        {"turkish": "Mükemmel", "arabic": "مکمل", "level": 4, "category": "Tam"},
        {"turkish": "Mükerrep", "arabic": "مکرر", "level": 4, "category": "Tekrarlı"},
        {"turkish": "Müktesebat", "arabic": "مکتسبات", "level": 4, "category": "Kazanımlar"},
        {"turkish": "Mümtaz", "arabic": "ممتاز", "level": 4, "category": "Seçkin"},
        {"turkish": "Mümteni", "arabic": "ممتنع", "level": 4, "category": "İmtina eden"},
        {"turkish": "Mümessil", "arabic": "ممثل", "level": 4, "category": "Temsilci"},
        {"turkish": "Mümaşat", "arabic": "مماشاة", "level": 4, "category": "Uzlaşma"},
        {"turkish": "Mümanaât", "arabic": "ممانعة", "level": 4, "category": "Engelleme"},
        {"turkish": "Mümaselet", "arabic": "مماثلة", "level": 4, "category": "Benzerlik"},
        {"turkish": "Mümarese", "arabic": "مماراسة", "level": 4, "category": "Alıştırma"},
        {"turkish": "Münademe", "arabic": "مندمة", "level": 4, "category": "Pişmanlık"},
        {"turkish": "Münakaşa", "arabic": "مناقشة", "level": 4, "category": "Tartışma"},
        {"turkish": "Münazara", "arabic": "مناظرة", "level": 4, "category": "Münazara"},
        {"turkish": "Münasebat", "arabic": "مناسبات", "level": 4, "category": "İlişkiler"},
        {"turkish": "Münaferet", "arabic": "منافرة", "level": 4, "category": "Nefret"},
        {"turkish": "Mülakat", "arabic": "ملاقاة", "level": 4, "category": "Görüşme"},
        {"turkish": "Münacat", "arabic": "مناجاة", "level": 4, "category": "Yakarış"},
        {"turkish": "Münacaat", "arabic": "مناجاة", "level": 4, "category": "Fısıltı"},
        {"turkish": "Muhtesib", "arabic": "محتسب", "level": 4, "category": "Denetleyici"},
        {"turkish": "Muhabbet", "arabic": "محبة", "level": 4, "category": "Sevgi"},
        {"turkish": "Muhavere", "arabic": "محاورة", "level": 4, "category": "Konuşma"},
        {"turkish": "Muhakeme", "arabic": "محاکمة", "level": 4, "category": "Yargılama"},
        {"turkish": "Muhasebe", "arabic": "محاسبة", "level": 4, "category": "Hesap"},
        {"turkish": "Muhafaza", "arabic": "محافظة", "level": 4, "category": "Koruma"},
        {"turkish": "Muhafız", "arabic": "محافظ", "level": 4, "category": "Koruyucu"},
        {"turkish": "Muharebe", "arabic": "محاربة", "level": 4, "category": "Savaş"},
        {"turkish": "Muharrik", "arabic": "محرک", "level": 4, "category": "Hareket ettirici"},
        {"turkish": "Muhtasar", "arabic": "مختصر", "level": 4, "category": "Özet"},
        {"turkish": "Muhtar", "arabic": "مختار", "level": 4, "category": "Seçilmiş"},
        {"turkish": "Muhtaç", "arabic": "محتاج", "level": 4, "category": "İhtiyaç sahibi"},
        {"turkish": "Muhteva", "arabic": "محتوى", "level": 4, "category": "İçerik"},
        
        # Level 5 - Master (100 words)
        {"turkish": "Tevekkül", "arabic": "توکل", "level": 5, "category": "Teslimiyet"},
        {"turkish": "Tevazu", "arabic": "تواضع", "level": 5, "category": "Alçakgönüllülük"},
        {"turkish": "Tevbe", "arabic": "توبة", "level": 5, "category": "Pişmanlık"},
        {"turkish": "Teveccüh", "arabic": "توجه", "level": 5, "category": "Yönelme"},
        {"turkish": "Tevhid", "arabic": "توحید", "level": 5, "category": "Birleştirme"},
        {"turkish": "Tevil", "arabic": "تاویل", "level": 5, "category": "Yorum"},
        {"turkish": "Tevkil", "arabic": "توکیل", "level": 5, "category": "Yetki verme"},
        {"turkish": "Tevsik", "arabic": "توثیق", "level": 5, "category": "Belgeleme"},
        {"turkish": "Tevfik", "arabic": "توفیق", "level": 5, "category": "İlahi yardım"},
        {"turkish": "Tevzi", "arabic": "توزیع", "level": 5, "category": "Dağıtım"},
        {"turkish": "Tezyid", "arabic": "تزيید", "level": 5, "category": "Süsleme"},
        {"turkish": "Tezyif", "arabic": "تزییف", "level": 5, "category": "Sahteleştirme"},
        {"turkish": "Tezyin", "arabic": "تزيین", "level": 5, "category": "Süsleme"},
        {"turkish": "Tezkiye", "arabic": "تزکیة", "level": 5, "category": "Arındırma"},
        {"turkish": "Tezkir", "arabic": "تذکیر", "level": 5, "category": "Hatırlatma"},
        {"turkish": "Tesmiye", "arabic": "تسمیة", "level": 5, "category": "İsimlendirme"},
        {"turkish": "Tesavvur", "arabic": "تصور", "level": 5, "category": "Tasavvur"},
        {"turkish": "Tesavvuf", "arabic": "تصوف", "level": 5, "category": "Tasavvuf"},
        {"turkish": "Tesadüf", "arabic": "تصادف", "level": 5, "category": "Rastlantı"},
        {"turkish": "Tesaduk", "arabic": "تصادق", "level": 5, "category": "Doğrulama"},
        {"turkish": "Tesahüp", "arabic": "تصاحب", "level": 5, "category": "Arkadaşlık"},
        {"turkish": "Tesahüm", "arabic": "تساهم", "level": 5, "category": "Katkıda bulunma"},
        {"turkish": "Tesahür", "arabic": "تساهر", "level": 5, "category": "Uyanık kalma"},
        {"turkish": "Tesalüt", "arabic": "تسلط", "level": 5, "category": "Tahakküm"},
        {"turkish": "Tesanüt", "arabic": "تساند", "level": 5, "category": "Dayanışma"},
        {"turkish": "Tesavir", "arabic": "تصاویر", "level": 5, "category": "Resimler"},
        {"turkish": "Tesbih", "arabic": "تسبیح", "level": 5, "category": "Tesbih etme"},
        {"turkish": "Tesbit", "arabic": "تثبیت", "level": 5, "category": "Sabitleme"},
        {"turkish": "Tescil", "arabic": "تسجیل", "level": 5, "category": "Kayıt"},
        {"turkish": "Teşbih", "arabic": "تشبیه", "level": 5, "category": "Benzetme"},
        {"turkish": "Teşebbüs", "arabic": "تشبث", "level": 5, "category": "Girişim"},
        {"turkish": "Teşekkül", "arabic": "تشکل", "level": 5, "category": "Oluşum"},
        {"turkish": "Teşekkür", "arabic": "تشکر", "level": 5, "category": "Teşekkür"},
        {"turkish": "Teşettüt", "arabic": "تشتت", "level": 5, "category": "Dağılma"},
        {"turkish": "Teşhis", "arabic": "تشخیص", "level": 5, "category": "Teşhis"},
        {"turkish": "Teşhir", "arabic": "تشهیر", "level": 5, "category": "Sergileme"},
        {"turkish": "Teşkil", "arabic": "تشکیل", "level": 5, "category": "Oluşturma"},
        {"turkish": "Teşmil", "arabic": "تشمیل", "level": 5, "category": "Genişletme"},
        {"turkish": "Teşmit", "arabic": "تشمیت", "level": 5, "category": "Gıpta"},
        {"turkish": "Teşri", "arabic": "تشریع", "level": 5, "category": "Yasama"},
        {"turkish": "Teşrif", "arabic": "تشریف", "level": 5, "category": "Onurlandırma"},
        {"turkish": "Teşrik", "arabic": "تشریک", "level": 5, "category": "Ortak yapma"},
        {"turkish": "Teşrih", "arabic": "تشریح", "level": 5, "category": "Anatomi"},
        {"turkish": "Teşvik", "arabic": "تشویق", "level": 5, "category": "Teşvik"},
        {"turkish": "Teşviş", "arabic": "تشویش", "level": 5, "category": "Karıştırma"},
        {"turkish": "Teşyid", "arabic": "تشیید", "level": 5, "category": "İnşa"},
        {"turkish": "Teşyii", "arabic": "تشییع", "level": 5, "category": "Uğurlama"},
        {"turkish": "Teşehhüd", "arabic": "تشهد", "level": 5, "category": "Şehadet getirme"},
        {"turkish": "Tekabül", "arabic": "تقابل", "level": 5, "category": "Karşılık gelme"},
        {"turkish": "Tekaddüm", "arabic": "تقدم", "level": 5, "category": "İlerleme"},
        {"turkish": "Tekarrür", "arabic": "تقرر", "level": 5, "category": "Kararlaşma"},
        {"turkish": "Tekasüm", "arabic": "تقاسم", "level": 5, "category": "Paylaşma"},
        {"turkish": "Tekatü", "arabic": "تقاطع", "level": 5, "category": "Kesişme"},
        {"turkish": "Tekazu", "arabic": "تقاضی", "level": 5, "category": "Talep"},
        {"turkish": "Tekayyüt", "arabic": "تقیید", "level": 5, "category": "Kayıt"},
        {"turkish": "Tekbil", "arabic": "تقبیل", "level": 5, "category": "Öpme"},
        {"turkish": "Tekbir", "arabic": "تکبیر", "level": 5, "category": "Tekbir getirme"},
        {"turkish": "Tekdim", "arabic": "تقدیم", "level": 5, "category": "Sunma"},
        {"turkish": "Tekdir", "arabic": "تقدیر", "level": 5, "category": "Takdir"},
        {"turkish": "Tekeffül", "arabic": "تکفل", "level": 5, "category": "Üstlenme"},
        {"turkish": "Tekelüf", "arabic": "تکلف", "level": 5, "category": "Gösteriş"},
        {"turkish": "Tekemmül", "arabic": "تکمل", "level": 5, "category": "Olgunlaşma"},
        {"turkish": "Tekessür", "arabic": "تکثر", "level": 5, "category": "Çoğalma"},
        {"turkish": "Tekezzüb", "arabic": "تکذب", "level": 5, "category": "Yalanlama"},
        {"turkish": "Tekriben", "arabic": "تقریبا", "level": 5, "category": "Yaklaşık"},
        {"turkish": "Tekrir", "arabic": "تکریر", "level": 5, "category": "Tekrar"},
        {"turkish": "Tekrim", "arabic": "تکریم", "level": 5, "category": "İkram"},
        {"turkish": "Tekris", "arabic": "تکریس", "level": 5, "category": "Adama"},
        {"turkish": "Teksir", "arabic": "تکثیر", "level": 5, "category": "Çoğaltma"},
        {"turkish": "Teksim", "arabic": "تقسیم", "level": 5, "category": "Bölme"},
        {"turkish": "Teksir", "arabic": "تکسیر", "level": 5, "category": "Kırma"},
        {"turkish": "Teklif", "arabic": "تکلیف", "level": 5, "category": "Görevlendirme"},
        {"turkish": "Teklil", "arabic": "تکلیل", "level": 5, "category": "Taçlandırma"},
        {"turkish": "Teklit", "arabic": "تقلید", "level": 5, "category": "Taklit"},
        {"turkish": "Tekmil", "arabic": "تکمیل", "level": 5, "category": "Tamamlama"},
        {"turkish": "Teknik", "arabic": "تکنیک", "level": 5, "category": "Teknik"},
        {"turkish": "Teknoloji", "arabic": "تکنولوجیا", "level": 5, "category": "Teknoloji"},
        {"turkish": "Tekrar", "arabic": "تکرار", "level": 5, "category": "Tekrar"},
        {"turkish": "Tekrim", "arabic": "تکریم", "level": 5, "category": "Saygı gösterme"},
        {"turkish": "Teksif", "arabic": "تکثیف", "level": 5, "category": "Yoğunlaştırma"},
        {"turkish": "Telvic", "arabic": "تلویح", "level": 5, "category": "İma"},
        {"turkish": "Telvih", "arabic": "تلویح", "level": 5, "category": "İma etme"},
        {"turkish": "Telvin", "arabic": "تلوین", "level": 5, "category": "Renklendirme"},
        {"turkish": "Temadi", "arabic": "تمادی", "level": 5, "category": "Süreklilik"},
        {"turkish": "Temaül", "arabic": "تمایل", "level": 5, "category": "Eğilim"},
        {"turkish": "Temayüz", "arabic": "تمایز", "level": 5, "category": "Ayrışma"},
        {"turkish": "Temasül", "arabic": "تماثل", "level": 5, "category": "Benzerlik"},
        {"turkish": "Temehhür", "arabic": "تمهر", "level": 5, "category": "Ustalık"},
        {"turkish": "Temerküz", "arabic": "تمرکز", "level": 5, "category": "Yoğunlaşma"},
        {"turkish": "Temerrud", "arabic": "تمرد", "level": 5, "category": "İsyan"},
        {"turkish": "Temerrus", "arabic": "تمرس", "level": 5, "category": "Tecrübe"},
        {"turkish": "Temessük", "arabic": "تمسک", "level": 5, "category": "Yapışma"},
        {"turkish": "Temsil", "arabic": "تمثیل", "level": 5, "category": "Temsil"},
        {"turkish": "Temsilat", "arabic": "تمثیلات", "level": 5, "category": "Temsiliyetler"},
        {"turkish": "Temyiz", "arabic": "تمییز", "level": 5, "category": "Ayırma"},
        {"turkish": "Tenaküz", "arabic": "تناقض", "level": 5, "category": "Çelişki"},
        {"turkish": "Tenakul", "arabic": "تناقل", "level": 5, "category": "Aktarma"},
        {"turkish": "Tenasül", "arabic": "تناسل", "level": 5, "category": "Üreme"},
        {"turkish": "Tenasüp", "arabic": "تناسب", "level": 5, "category": "Orantı"},
        {"turkish": "Tenasüh", "arabic": "تناسخ", "level": 5, "category": "Reenkarnasyon"},
        {"turkish": "Tenasur", "arabic": "تناصر", "level": 5, "category": "Yardımlaşma"},
        {"turkish": "Tenaub", "arabic": "تناوب", "level": 5, "category": "Dönüşümlülük"},
        {"turkish": "Tenazul", "arabic": "تنازل", "level": 5, "category": "Vazgeçme"},
        {"turkish": "Tenazur", "arabic": "تناظر", "level": 5, "category": "Simetri"},
        {"turkish": "Tenazzül", "arabic": "تنزل", "level": 5, "category": "Alçalma"},
        {"turkish": "Tenazzu", "arabic": "تنزه", "level": 5, "category": "Uzak durma"},
        {"turkish": "Tenbel", "arabic": "تنبل", "level": 5, "category": "Tembel"},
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