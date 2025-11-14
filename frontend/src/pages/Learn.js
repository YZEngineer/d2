import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { API } from "../App";
import { ArrowLeft, Volume2, Star, Check } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";

const Learn = ({ settings }) => {
  const [words, setWords] = useState([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [starredIds, setStarredIds] = useState(new Set());
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchWords();
    fetchStarred();
  }, []);

  const fetchWords = async () => {
    try {
      const response = await axios.get(`${API}/words/lesson`);
      setWords(response.data);
      setLoading(false);
    } catch (e) {
      console.error("Error fetching words:", e);
      toast.error("Kelimeler yüklenirken hata oluştu");
      setLoading(false);
    }
  };

  const fetchStarred = async () => {
    try {
      const response = await axios.get(`${API}/starred`);
      const ids = new Set(response.data.map(w => w.id));
      setStarredIds(ids);
    } catch (e) {
      console.error("Error fetching starred:", e);
    }
  };

  const handleSpeak = (text, lang = 'tr') => {
    if (!settings.tts_enabled) return;
    
    if ('speechSynthesis' in window) {
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = lang === 'tr' ? 'tr-TR' : 'ar-SA';
      utterance.rate = 0.9;
      window.speechSynthesis.speak(utterance);
    }
  };

  const toggleStar = async (word) => {
    try {
      if (starredIds.has(word.id)) {
        await axios.delete(`${API}/starred/${word.id}`);
        setStarredIds(prev => {
          const newSet = new Set(prev);
          newSet.delete(word.id);
          return newSet;
        });
        toast.success("Yıldız kaldırıldı");
      } else {
        await axios.post(`${API}/starred?word_id=${word.id}`);
        setStarredIds(prev => new Set([...prev, word.id]));
        toast.success("Yıldıza eklendi");
      }
    } catch (e) {
      console.error("Error toggling star:", e);
      toast.error("İşlem başarısız");
    }
  };

  const handleNext = () => {
    if (currentIndex < words.length - 1) {
      setCurrentIndex(currentIndex + 1);
      setFlipped(false);
    }
  };

  const handlePrevious = () => {
    if (currentIndex > 0) {
      setCurrentIndex(currentIndex - 1);
      setFlipped(false);
    }
  };

  const handleFinish = () => {
    toast.success("Ders tamamlandı! Şimdi test yapabilirsiniz.");
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--bg-primary)' }}>
        <div className="text-center">
          <div className="inline-block h-12 w-12 animate-spin rounded-full border-4 border-solid border-current border-r-transparent" style={{ color: 'var(--accent)' }}></div>
          <p className="mt-4" style={{ color: 'var(--text-secondary)' }}>Yükleniyor...</p>
        </div>
      </div>
    );
  }

  if (words.length === 0) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--bg-primary)' }}>
        <div className="text-center">
          <p style={{ color: 'var(--text-secondary)' }}>Kelime bulunamadı</p>
          <Link to="/">
            <Button className="mt-4" data-testid="back-home-btn">Ana Sayfaya Dön</Button>
          </Link>
        </div>
      </div>
    );
  }

  const currentWord = words[currentIndex];
  const progress = ((currentIndex + 1) / words.length) * 100;

  return (
    <div className="min-h-screen" style={{ backgroundColor: 'var(--bg-primary)' }}>
      {/* Header */}
      <header className="glass-card mx-8 mt-8 p-6 fade-in">
        <div className="flex items-center justify-between">
          <Link to="/">
            <Button data-testid="back-btn" variant="ghost" size="icon" className="h-12 w-12">
              <ArrowLeft className="h-6 w-6" style={{ color: 'var(--text-secondary)' }} />
            </Button>
          </Link>
          <div className="flex-1 mx-8">
            <div className="flex justify-between items-center mb-2">
              <span className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>
                Kelime {currentIndex + 1} / {words.length}
              </span>
              <span className="text-sm font-medium" style={{ color: 'var(--accent)' }}>
                {Math.round(progress)}%
              </span>
            </div>
            <div className="progress-bar">
              <div className="progress-fill" style={{ width: `${progress}%` }}></div>
            </div>
          </div>
        </div>
      </header>

      {/* Word Card */}
      <div className="flex items-center justify-center mt-16 px-8">
        <div className="w-full max-w-2xl">
          <div 
            data-testid="word-card"
            className="glass-card p-12 text-center cursor-pointer scale-in"
            onClick={() => setFlipped(!flipped)}
            style={{ minHeight: '400px', display: 'flex', flexDirection: 'column', justifyContent: 'center' }}
          >
            {!flipped ? (
              <div className="fade-in">
                <div className="text-sm font-medium mb-4" style={{ color: 'var(--text-muted)' }}>
                  TÜRKÇE
                </div>
                <h2 className="text-6xl font-bold mb-6" style={{ color: 'var(--text-primary)' }}>
                  {currentWord.turkish}
                </h2>
                {settings.tts_enabled && (
                  <Button
                    data-testid="speak-turkish-btn"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleSpeak(currentWord.turkish, 'tr');
                    }}
                    variant="ghost"
                    size="icon"
                    className="h-16 w-16 rounded-full"
                    style={{ backgroundColor: 'var(--bg-accent)' }}
                  >
                    <Volume2 className="h-8 w-8" style={{ color: 'var(--accent)' }} />
                  </Button>
                )}
                <p className="text-sm mt-8" style={{ color: 'var(--text-muted)' }}>
                  Çevirmek için karta tıklayın
                </p>
              </div>
            ) : (
              <div className="fade-in">
                <div className="text-sm font-medium mb-4" style={{ color: 'var(--text-muted)' }}>
                  ARAPÇA
                </div>
                <h2 className="text-6xl font-bold mb-6" style={{ color: 'var(--text-primary)', direction: 'rtl' }}>
                  {currentWord.arabic}
                </h2>
                {settings.tts_enabled && (
                  <Button
                    data-testid="speak-arabic-btn"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleSpeak(currentWord.arabic, 'ar');
                    }}
                    variant="ghost"
                    size="icon"
                    className="h-16 w-16 rounded-full"
                    style={{ backgroundColor: 'var(--bg-accent)' }}
                  >
                    <Volume2 className="h-8 w-8" style={{ color: 'var(--accent)' }} />
                  </Button>
                )}
                {currentWord.category && (
                  <div className="mt-8">
                    <span 
                      className="inline-block px-4 py-2 rounded-full text-sm font-medium"
                      style={{ backgroundColor: 'var(--bg-accent)', color: 'var(--accent)' }}
                    >
                      {currentWord.category}
                    </span>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Actions */}
          <div className="flex items-center justify-between mt-8">
            <Button
              data-testid="star-btn"
              onClick={() => toggleStar(currentWord)}
              variant="ghost"
              size="icon"
              className="h-12 w-12"
            >
              <Star 
                className="h-6 w-6" 
                style={{ color: 'var(--accent)' }}
                fill={starredIds.has(currentWord.id) ? 'var(--accent)' : 'none'}
              />
            </Button>

            <div className="flex gap-4">
              <Button
                data-testid="previous-btn"
                onClick={handlePrevious}
                disabled={currentIndex === 0}
                variant="outline"
              >
                Önceki
              </Button>
              
              {currentIndex < words.length - 1 ? (
                <Button
                  data-testid="next-btn"
                  onClick={handleNext}
                  style={{ backgroundColor: 'var(--accent)', color: 'white' }}
                >
                  Sonraki
                </Button>
              ) : (
                <Link to="/test">
                  <Button
                    data-testid="finish-btn"
                    onClick={handleFinish}
                    style={{ backgroundColor: 'var(--accent)', color: 'white' }}
                  >
                    <Check className="h-5 w-5 mr-2" />
                    Testi Başlat
                  </Button>
                </Link>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Learn;