import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { API } from "../App";
import { ArrowLeft, Star, Volume2, Trash2 } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";

const Starred = ({ settings }) => {
  const [words, setWords] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchStarredWords();
  }, []);

  const fetchStarredWords = async () => {
    try {
      const response = await axios.get(`${API}/starred`);
      setWords(response.data);
      setLoading(false);
    } catch (e) {
      console.error("Error fetching starred words:", e);
      toast.error("Yıldızlı kelimeler yüklenirken hata oluştu");
      setLoading(false);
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

  const handleUnstar = async (wordId) => {
    try {
      await axios.delete(`${API}/starred/${wordId}`);
      setWords(words.filter(w => w.id !== wordId));
      toast.success("Yıldız kaldırıldı");
    } catch (e) {
      console.error("Error removing star:", e);
      toast.error("İşlem başarısız");
    }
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
          <h1 className="text-3xl lg:text-4xl font-bold" style={{ color: 'var(--text-primary)' }}>
            Yıldızlı Kelimeler
          </h1>
          <div className="w-12"></div>
        </div>
      </header>

      {/* Words List */}
      <div className="max-w-4xl mx-auto px-8 mt-8 mb-8">
        {words.length === 0 ? (
          <Card data-testid="no-starred" className="glass-card scale-in">
            <CardContent className="p-12 text-center">
              <Star className="h-16 w-16 mx-auto mb-4" style={{ color: 'var(--text-muted)' }} />
              <h3 className="text-xl font-semibold mb-2" style={{ color: 'var(--text-primary)' }}>
                Henüz yıldızlı kelime yok
              </h3>
              <p style={{ color: 'var(--text-secondary)' }}>
                Öğrenme sayfasında kelimeleri yıldızlayarak buraya ekleyebilirsiniz
              </p>
              <Link to="/learn">
                <Button data-testid="go-learn-btn" className="mt-6" style={{ backgroundColor: 'var(--accent)', color: 'white' }}>
                  Öğrenmeye Başla
                </Button>
              </Link>
            </CardContent>
          </Card>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {words.map((word, idx) => (
              <Card 
                key={word.id} 
                data-testid={`starred-word-${idx}`}
                className="glass-card slide-in" 
                style={{ animationDelay: `${idx * 0.05}s` }}
              >
                <CardContent className="p-6">
                  <div className="flex items-start justify-between mb-4">
                    <div className="flex-1">
                      <h3 className="text-2xl font-bold mb-2" style={{ color: 'var(--text-primary)' }}>
                        {word.turkish}
                      </h3>
                      <p className="text-2xl" style={{ color: 'var(--text-secondary)', direction: 'rtl' }}>
                        {word.arabic}
                      </p>
                    </div>
                    <Button
                      data-testid={`unstar-btn-${idx}`}
                      onClick={() => handleUnstar(word.id)}
                      variant="ghost"
                      size="icon"
                      className="h-10 w-10"
                    >
                      <Trash2 className="h-5 w-5" style={{ color: 'var(--text-muted)' }} />
                    </Button>
                  </div>
                  
                  {word.category && (
                    <span 
                      className="inline-block px-3 py-1 rounded-full text-xs font-medium mb-4"
                      style={{ backgroundColor: 'var(--bg-accent)', color: 'var(--accent)' }}
                    >
                      {word.category}
                    </span>
                  )}

                  {settings.tts_enabled && (
                    <div className="flex gap-2 mt-4">
                      <Button
                        data-testid={`speak-turkish-${idx}`}
                        onClick={() => handleSpeak(word.turkish, 'tr')}
                        variant="outline"
                        size="sm"
                        className="flex-1"
                      >
                        <Volume2 className="h-4 w-4 mr-2" />
                        Türkçe
                      </Button>
                      <Button
                        data-testid={`speak-arabic-${idx}`}
                        onClick={() => handleSpeak(word.arabic, 'ar')}
                        variant="outline"
                        size="sm"
                        className="flex-1"
                      >
                        <Volume2 className="h-4 w-4 mr-2" />
                        Arapça
                      </Button>
                    </div>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default Starred;