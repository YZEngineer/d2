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
  const [showMatching, setShowMatching] = useState(false);
  const [matchingPairs, setMatchingPairs] = useState([]);
  const [selectedCards, setSelectedCards] = useState([]);
  const [matchedPairs, setMatchedPairs] = useState(new Set());
  const [attempts, setAttempts] = useState(0);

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
    } else {
      // Start matching game
      startMatchingGame();
    }
  };

  const handlePrevious = () => {
    if (currentIndex > 0) {
      setCurrentIndex(currentIndex - 1);
      setFlipped(false);
    }
  };

  const startMatchingGame = () => {
    // Create pairs for matching
    const turkishCards = words.map((w, idx) => ({
      id: `tr-${idx}`,
      wordId: w.id,
      text: w.turkish,
      lang: 'tr',
      type: 'turkish'
    }));

    const arabicCards = words.map((w, idx) => ({
      id: `ar-${idx}`,
      wordId: w.id,
      text: w.arabic,
      lang: 'ar',
      type: 'arabic'
    }));

    // Shuffle all cards
    const allCards = [...turkishCards, ...arabicCards].sort(() => Math.random() - 0.5);
    setMatchingPairs(allCards);
    setShowMatching(true);
  };

  const handleCardClick = (card) => {
    if (selectedCards.length >= 2) return;
    if (selectedCards.find(c => c.id === card.id)) return;
    if (matchedPairs.has(card.wordId)) return;

    const newSelected = [...selectedCards, card];
    setSelectedCards(newSelected);

    if (newSelected.length === 2) {
      setAttempts(attempts + 1);
      // Check if match
      if (newSelected[0].wordId === newSelected[1].wordId) {
        // Matched!
        setTimeout(() => {
          setMatchedPairs(prev => new Set([...prev, card.wordId]));
          setSelectedCards([]);
          toast.success("Doğru eşleştirme!");

          // Check if all matched
          if (matchedPairs.size + 1 === words.length) {
            setTimeout(() => {
              saveProgress();
            }, 1000);
          }
        }, 500);
      } else {
        // Not matched
        setTimeout(() => {
          setSelectedCards([]);
          toast.error("Yanlış eşleştirme, tekrar deneyin");
        }, 1000);
      }
    }
  };

  const saveProgress = async () => {
    try {
      // Save all words as learned
      const results = words.map(w => ({
        word_id: w.id,
        is_correct: true
      }));
      await axios.post(`${API}/test/submit`, { results });
      toast.success("Tebrikler! Tüm kelimeleri öğrendiniz!");
    } catch (e) {
      console.error("Error saving progress:", e);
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

  // Matching Game View
  if (showMatching) {
    return (
      <div className="min-h-screen" style={{ backgroundColor: 'var(--bg-primary)' }}>
        {/* Header */}
        <header className="glass-card mx-8 mt-8 p-6 fade-in">
          <div className="flex items-center justify-between">
            <h2 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>
              Kelimeleri Eşleştirin
            </h2>
            <div className="text-right">
              <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>Eşleşen: {matchedPairs.size}/{words.length}</p>
              <p className="text-sm" style={{ color: 'var(--text-muted)' }}>Deneme: {attempts}</p>
            </div>
          </div>
        </header>

        {/* Matching Cards */}
        <div className="max-w-6xl mx-auto px-8 mt-8">
          {matchedPairs.size === words.length ? (
            <Card data-testid="matching-complete" className="glass-card scale-in">
              <CardContent className="p-12 text-center">
                <div className="h-24 w-24 rounded-full mx-auto flex items-center justify-center mb-6" style={{ backgroundColor: 'var(--bg-accent)' }}>
                  <Check className="h-12 w-12" style={{ color: 'var(--accent)' }} />
                </div>
                <h3 className="text-4xl font-bold mb-4" style={{ color: 'var(--text-primary)' }}>
                  Tebrikler!
                </h3>
                <p className="text-lg mb-8" style={{ color: 'var(--text-secondary)' }}>
                  Tüm kelimeleri başarıyla eşleştirdiniz! ({attempts} denemede)
                </p>
                <Link to="/">
                  <Button data-testid="back-dashboard-btn" style={{ backgroundColor: 'var(--accent)', color: 'white' }}>
                    Ana Sayfaya Dön
                  </Button>
                </Link>
              </CardContent>
            </Card>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
              {matchingPairs.map((card, idx) => {
                const isSelected = selectedCards.find(c => c.id === card.id);
                const isMatched = matchedPairs.has(card.wordId);
                const isWrong = selectedCards.length === 2 && isSelected && selectedCards[0].wordId !== selectedCards[1].wordId;

                return (
                  <button
                    key={card.id}
                    data-testid={`matching-card-${idx}`}
                    onClick={() => handleCardClick(card)}
                    disabled={isMatched}
                    className="glass-card p-6 text-center transition-all slide-in"
                    style={{
                      animationDelay: `${idx * 0.05}s`,
                      cursor: isMatched ? 'default' : 'pointer',
                      borderColor: isMatched ? 'var(--accent)' : isSelected ? (isWrong ? '#ef4444' : 'var(--accent)') : 'var(--border)',
                      borderWidth: (isMatched || isSelected) ? '2px' : '1px',
                      backgroundColor: isMatched ? 'rgba(45, 154, 111, 0.2)' : isSelected ? (isWrong ? 'rgba(239, 68, 68, 0.1)' : 'rgba(45, 154, 111, 0.1)') : undefined,
                      opacity: isMatched ? 0.6 : 1,
                      minHeight: '120px',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center'
                    }}
                  >
                    <p 
                      className="text-xl font-bold" 
                      style={{ 
                        color: 'var(--text-primary)', 
                        direction: card.type === 'arabic' ? 'rtl' : 'ltr',
                        wordBreak: 'break-word'
                      }}
                    >
                      {card.text}
                    </p>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </div>
    );
  }

  // Learning Cards View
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
              
              <Button
                data-testid="next-btn"
                onClick={handleNext}
                style={{ backgroundColor: 'var(--accent)', color: 'white' }}
              >
                {currentIndex < words.length - 1 ? 'Sonraki' : 'Eşleştirmeye Başla'}
              </Button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Learn;