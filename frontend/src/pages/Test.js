import { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import axios from "axios";
import { API } from "../App";
import { ArrowLeft, Check, X, Trophy } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";

const Test = ({ settings }) => {
  const navigate = useNavigate();
  const [words, setWords] = useState([]);
  const [progressWords, setProgressWords] = useState([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [selectedAnswer, setSelectedAnswer] = useState(null);
  const [showResult, setShowResult] = useState(false);
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(true);
  const [testComplete, setTestComplete] = useState(false);
  const [options, setOptions] = useState([]);

  useEffect(() => {
    fetchLearnedWords();
  }, []);

  useEffect(() => {
    if (words.length > 0 && currentIndex < words.length) {
      generateOptions();
    }
  }, [currentIndex, words]);

  const fetchLearnedWords = async () => {
    try {
      // Get progress to find learned words
      const progressResponse = await axios.get(`${API}/progress/all`);
      const learnedWordIds = progressResponse.data.map(p => p.word_id);

      if (learnedWordIds.length === 0) {
        toast.error("Henüz öğrenilmiş kelime yok. Önce öğrenme modunu tamamlayın.");
        setLoading(false);
        return;
      }

      // Get all words
      const wordsResponse = await axios.get(`${API}/words?limit=1000`);
      const allWords = wordsResponse.data;

      // Filter learned words
      const learned = allWords.filter(w => learnedWordIds.includes(w.id));
      
      if (learned.length < 4) {
        toast.error("Test için en az 4 kelime öğrenmiş olmalısınız.");
        setLoading(false);
        return;
      }

      // Select random 10 words for test (or all if less than 10)
      const testCount = Math.min(10, learned.length);
      const selectedWords = learned.sort(() => Math.random() - 0.5).slice(0, testCount);

      setWords(selectedWords);
      setProgressWords(allWords);
      setLoading(false);
    } catch (e) {
      console.error("Error fetching learned words:", e);
      toast.error("Kelimeler yüklenirken hata oluştu");
      setLoading(false);
    }
  };

  const generateOptions = () => {
    const currentWord = words[currentIndex];
    const otherWords = progressWords.filter(w => w.id !== currentWord.id);
    const shuffled = otherWords.sort(() => Math.random() - 0.5);
    const wrongOptions = shuffled.slice(0, 3);
    const allOptions = [currentWord, ...wrongOptions].sort(() => Math.random() - 0.5);
    setOptions(allOptions);
  };

  const handleAnswer = (word) => {
    if (showResult) return;
    
    setSelectedAnswer(word);
    setShowResult(true);

    const currentWord = words[currentIndex];
    const isCorrect = word.id === currentWord.id;

    setResults([...results, {
      word_id: currentWord.id,
      is_correct: isCorrect
    }]);

    if (isCorrect) {
      toast.success("Doğru!");
    } else {
      toast.error("Yanlış!");
    }
  };

  const handleNext = () => {
    if (currentIndex < words.length - 1) {
      setCurrentIndex(currentIndex + 1);
      setSelectedAnswer(null);
      setShowResult(false);
    } else {
      submitTest();
    }
  };

  const submitTest = async () => {
    try {
      await axios.post(`${API}/test/submit`, { results });
      setTestComplete(true);
    } catch (e) {
      console.error("Error submitting test:", e);
      toast.error("Test gönderilemedi");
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

  if (testComplete) {
    const correctCount = results.filter(r => r.is_correct).length;
    const accuracy = (correctCount / results.length) * 100;

    return (
      <div className="min-h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--bg-primary)' }}>
        <Card data-testid="test-result" className="glass-card w-full max-w-md mx-8 scale-in">
          <CardContent className="p-12 text-center">
            <div className="h-24 w-24 rounded-full mx-auto flex items-center justify-center mb-6" style={{ backgroundColor: 'var(--bg-accent)' }}>
              <Trophy className="h-12 w-12" style={{ color: 'var(--accent)' }} />
            </div>
            <h2 className="text-4xl font-bold mb-4" style={{ color: 'var(--text-primary)' }}>
              Test Tamamlandı!
            </h2>
            <div className="space-y-4 mb-8">
              <div>
                <p className="text-sm" style={{ color: 'var(--text-muted)' }}>Doğru Cevaplar</p>
                <p className="text-3xl font-bold" style={{ color: 'var(--accent)' }}>{correctCount}/{results.length}</p>
              </div>
              <div>
                <p className="text-sm" style={{ color: 'var(--text-muted)' }}>Başarı Oranı</p>
                <p className="text-3xl font-bold" style={{ color: 'var(--accent)' }}>{Math.round(accuracy)}%</p>
              </div>
            </div>
            <Link to="/">
              <Button data-testid="back-dashboard-btn" className="w-full" style={{ backgroundColor: 'var(--accent)', color: 'white' }}>
                Ana Sayfaya Dön
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (words.length === 0) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--bg-primary)' }}>
        <Card className="glass-card w-full max-w-md mx-8">
          <CardContent className="p-12 text-center">
            <h3 className="text-2xl font-bold mb-4" style={{ color: 'var(--text-primary)' }}>
              Test İçin Yeterli Kelime Yok
            </h3>
            <p className="mb-6" style={{ color: 'var(--text-secondary)' }}>
              Test yapabilmek için önce öğrenme modundan en az 4 kelime öğrenmelisiniz.
            </p>
            <Link to="/learn">
              <Button data-testid="go-learn-btn" style={{ backgroundColor: 'var(--accent)', color: 'white' }}>
                Öğrenmeye Başla
              </Button>
            </Link>
          </CardContent>
        </Card>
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
                Soru {currentIndex + 1} / {words.length}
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

      {/* Question */}
      <div className="max-w-3xl mx-auto px-8 mt-16">
        <div className="glass-card p-8 text-center mb-8 scale-in">
          <p className="text-sm font-medium mb-4" style={{ color: 'var(--text-muted)' }}>
            Bu kelimenin Arapça karşılığı hangisidir?
          </p>
          <h2 className="text-5xl font-bold" style={{ color: 'var(--text-primary)' }}>
            {currentWord.turkish}
          </h2>
        </div>

        {/* Options */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {options.map((word, idx) => {
            const isSelected = selectedAnswer?.id === word.id;
            const isCorrect = word.id === currentWord.id;
            const showCorrect = showResult && isCorrect;
            const showWrong = showResult && isSelected && !isCorrect;

            return (
              <button
                key={word.id}
                data-testid={`option-${idx}`}
                onClick={() => handleAnswer(word)}
                disabled={showResult}
                className="glass-card p-6 text-center transition-all slide-in"
                style={{
                  animationDelay: `${idx * 0.1}s`,
                  cursor: showResult ? 'default' : 'pointer',
                  borderColor: showCorrect ? 'var(--accent)' : showWrong ? '#ef4444' : 'var(--border)',
                  borderWidth: (showCorrect || showWrong) ? '2px' : '1px',
                  backgroundColor: showCorrect ? 'rgba(45, 154, 111, 0.1)' : showWrong ? 'rgba(239, 68, 68, 0.1)' : undefined
                }}
              >
                <div className="flex items-center justify-between">
                  <p className="text-3xl font-bold" style={{ color: 'var(--text-primary)', direction: 'rtl' }}>
                    {word.arabic}
                  </p>
                  {showCorrect && <Check className="h-6 w-6" style={{ color: 'var(--accent)' }} />}
                  {showWrong && <X className="h-6 w-6" style={{ color: '#ef4444' }} />}
                </div>
              </button>
            );
          })}
        </div>

        {/* Next Button */}
        {showResult && (
          <div className="flex justify-center mt-8 fade-in">
            <Button
              data-testid="next-question-btn"
              onClick={handleNext}
              size="lg"
              style={{ backgroundColor: 'var(--accent)', color: 'white' }}
            >
              {currentIndex < words.length - 1 ? 'Sonraki Soru' : 'Testi Bitir'}
            </Button>
          </div>
        )}
      </div>
    </div>
  );
};

export default Test;