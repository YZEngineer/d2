import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { API } from "../App";
import { BookOpen, Star, Settings, TrendingUp, Award, Target } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

const Dashboard = () => {
  const [stats, setStats] = useState({
    total_words_practiced: 0,
    total_correct: 0,
    total_incorrect: 0,
    accuracy: 0
  });

  useEffect(() => {
    fetchStats();
  }, []);

  const fetchStats = async () => {
    try {
      const response = await axios.get(`${API}/progress/stats`);
      setStats(response.data);
    } catch (e) {
      console.error("Error fetching stats:", e);
    }
  };

  return (
    <div className="min-h-screen" style={{ backgroundColor: 'var(--bg-primary)' }}>
      {/* Header */}
      <header className="glass-card mx-8 mt-8 p-6 fade-in">
        <div className="flex justify-between items-center">
          <div>
            <h1 className="text-4xl lg:text-5xl font-bold" style={{ color: 'var(--text-primary)' }}>
              Türkçe-Arapça Kelime Öğrenme
            </h1>
            <p className="text-lg mt-2" style={{ color: 'var(--text-secondary)' }}>
              Aynı telaffuz ve anlamlı kelimeleri öğrenin
            </p>
          </div>
          <Link to="/settings">
            <Button data-testid="settings-btn" variant="ghost" size="icon" className="h-12 w-12">
              <Settings className="h-6 w-6" style={{ color: 'var(--text-secondary)' }} />
            </Button>
          </Link>
        </div>
      </header>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mx-8 mt-8">
        <Card data-testid="stat-words-practiced" className="glass-card slide-in" style={{ animationDelay: '0.1s' }}>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>
              Öğrenilen Kelimeler
            </CardTitle>
            <BookOpen className="h-5 w-5" style={{ color: 'var(--accent)' }} />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold" style={{ color: 'var(--text-primary)' }}>
              {stats.total_words_practiced}
            </div>
          </CardContent>
        </Card>

        <Card data-testid="stat-correct" className="glass-card slide-in" style={{ animationDelay: '0.2s' }}>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>
              Doğru Cevaplar
            </CardTitle>
            <Award className="h-5 w-5" style={{ color: 'var(--accent)' }} />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold" style={{ color: 'var(--text-primary)' }}>
              {stats.total_correct}
            </div>
          </CardContent>
        </Card>

        <Card data-testid="stat-incorrect" className="glass-card slide-in" style={{ animationDelay: '0.3s' }}>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>
              Yanlış Cevaplar
            </CardTitle>
            <Target className="h-5 w-5" style={{ color: 'var(--accent)' }} />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold" style={{ color: 'var(--text-primary)' }}>
              {stats.total_incorrect}
            </div>
          </CardContent>
        </Card>

        <Card data-testid="stat-accuracy" className="glass-card slide-in" style={{ animationDelay: '0.4s' }}>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>
              Başarı Oranı
            </CardTitle>
            <TrendingUp className="h-5 w-5" style={{ color: 'var(--accent)' }} />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold" style={{ color: 'var(--text-primary)' }}>
              {stats.accuracy}%
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Action Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mx-8 mt-8 mb-8">
        <Link to="/learn" className="scale-in" style={{ animationDelay: '0.5s' }}>
          <Card data-testid="learn-card" className="glass-card hover:shadow-xl transition-all cursor-pointer h-full" style={{ borderColor: 'var(--accent)' }}>
            <CardHeader>
              <div className="h-16 w-16 rounded-full flex items-center justify-center mb-4" style={{ backgroundColor: 'var(--bg-accent)' }}>
                <BookOpen className="h-8 w-8" style={{ color: 'var(--accent)' }} />
              </div>
              <CardTitle className="text-2xl" style={{ color: 'var(--text-primary)' }}>Öğren</CardTitle>
            </CardHeader>
            <CardContent>
              <p style={{ color: 'var(--text-secondary)' }}>
                5 kelimelik kartlar ile yeni kelimeler öğrenin ve telaffuzlarını dinleyin
              </p>
            </CardContent>
          </Card>
        </Link>

        <Link to="/test" className="scale-in" style={{ animationDelay: '0.6s' }}>
          <Card data-testid="test-card" className="glass-card hover:shadow-xl transition-all cursor-pointer h-full" style={{ borderColor: 'var(--accent)' }}>
            <CardHeader>
              <div className="h-16 w-16 rounded-full flex items-center justify-center mb-4" style={{ backgroundColor: 'var(--bg-accent)' }}>
                <Target className="h-8 w-8" style={{ color: 'var(--accent)' }} />
              </div>
              <CardTitle className="text-2xl" style={{ color: 'var(--text-primary)' }}>Test</CardTitle>
            </CardHeader>
            <CardContent>
              <p style={{ color: 'var(--text-secondary)' }}>
                Öğrendiğiniz kelimeleri test edin ve bilginizi ölçün
              </p>
            </CardContent>
          </Card>
        </Link>

        <Link to="/starred" className="scale-in" style={{ animationDelay: '0.7s' }}>
          <Card data-testid="starred-card" className="glass-card hover:shadow-xl transition-all cursor-pointer h-full" style={{ borderColor: 'var(--accent)' }}>
            <CardHeader>
              <div className="h-16 w-16 rounded-full flex items-center justify-center mb-4" style={{ backgroundColor: 'var(--bg-accent)' }}>
                <Star className="h-8 w-8" style={{ color: 'var(--accent)' }} />
              </div>
              <CardTitle className="text-2xl" style={{ color: 'var(--text-primary)' }}>Yıldızlılar</CardTitle>
            </CardHeader>
            <CardContent>
              <p style={{ color: 'var(--text-secondary)' }}>
                Favorilerinize eklediğiniz kelimeleri tekrar edin
              </p>
            </CardContent>
          </Card>
        </Link>
      </div>
    </div>
  );
};

export default Dashboard;