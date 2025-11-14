import { useState } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { API } from "../App";
import { ArrowLeft, Volume2, VolumeX, Palette } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { toast } from "sonner";

const Settings = ({ settings, setSettings }) => {
  const [saving, setSaving] = useState(false);

  const themes = [
    { value: 'modern', label: 'Modern', description: 'Yeşil tonları ile modern tasarım' },
    { value: 'educational', label: 'Eğitim', description: 'Turuncu tonları ile sıcak tasarım' },
    { value: 'dark', label: 'Karanlık', description: 'Gece modu için karanlık tema' }
  ];

  const handleTTSToggle = async (enabled) => {
    const newSettings = { ...settings, tts_enabled: enabled };
    await saveSettings(newSettings);
  };

  const handleThemeChange = async (theme) => {
    const newSettings = { ...settings, theme };
    await saveSettings(newSettings);
  };

  const saveSettings = async (newSettings) => {
    setSaving(true);
    try {
      await axios.put(`${API}/settings`, newSettings);
      setSettings(newSettings);
      toast.success("Ayarlar kaydedildi");
    } catch (e) {
      console.error("Error saving settings:", e);
      toast.error("Ayarlar kaydedilemedi");
    } finally {
      setSaving(false);
    }
  };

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
            Ayarlar
          </h1>
          <div className="w-12"></div>
        </div>
      </header>

      {/* Settings */}
      <div className="max-w-3xl mx-auto px-8 mt-8 mb-8 space-y-6">
        {/* TTS Settings */}
        <Card data-testid="tts-settings" className="glass-card slide-in">
          <CardHeader>
            <CardTitle className="flex items-center gap-3" style={{ color: 'var(--text-primary)' }}>
              {settings.tts_enabled ? (
                <Volume2 className="h-6 w-6" style={{ color: 'var(--accent)' }} />
              ) : (
                <VolumeX className="h-6 w-6" style={{ color: 'var(--text-muted)' }} />
              )}
              Sesli Telaffuz (Text-to-Speech)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium" style={{ color: 'var(--text-primary)' }}>
                  Kelimeleri sesli dinle
                </p>
                <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
                  Kelimelerin Türkçe ve Arapça telaffuzunu dinleyebilirsiniz
                </p>
              </div>
              <Switch
                data-testid="tts-toggle"
                checked={settings.tts_enabled}
                onCheckedChange={handleTTSToggle}
                disabled={saving}
              />
            </div>
          </CardContent>
        </Card>

        {/* Theme Settings */}
        <Card data-testid="theme-settings" className="glass-card slide-in" style={{ animationDelay: '0.1s' }}>
          <CardHeader>
            <CardTitle className="flex items-center gap-3" style={{ color: 'var(--text-primary)' }}>
              <Palette className="h-6 w-6" style={{ color: 'var(--accent)' }} />
              Tema
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm mb-4" style={{ color: 'var(--text-secondary)' }}>
              Uygulamanın görünümünü özelleştirin
            </p>
            <div className="space-y-3">
              {themes.map((theme) => (
                <button
                  key={theme.value}
                  data-testid={`theme-${theme.value}`}
                  onClick={() => handleThemeChange(theme.value)}
                  disabled={saving}
                  className="w-full p-4 rounded-lg text-left transition-all"
                  style={{
                    backgroundColor: settings.theme === theme.value ? 'var(--bg-accent)' : 'transparent',
                    border: `2px solid ${settings.theme === theme.value ? 'var(--accent)' : 'var(--border)'}`,
                    cursor: saving ? 'not-allowed' : 'pointer'
                  }}
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="font-semibold" style={{ color: 'var(--text-primary)' }}>
                        {theme.label}
                      </p>
                      <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
                        {theme.description}
                      </p>
                    </div>
                    {settings.theme === theme.value && (
                      <div 
                        className="h-6 w-6 rounded-full flex items-center justify-center"
                        style={{ backgroundColor: 'var(--accent)' }}
                      >
                        <svg className="h-4 w-4 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                        </svg>
                      </div>
                    )}
                  </div>
                </button>
              ))}
            </div>
          </CardContent>
        </Card>

        {/* Info */}
        <Card data-testid="info-card" className="glass-card slide-in" style={{ animationDelay: '0.2s' }}>
          <CardContent className="p-6">
            <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
              Bu uygulama Türkçe ve Arapça arasında telaffuzu ve anlamı aynı olan kelimeleri öğrenmenize yardımcı olur. 
              Duolingo benzeri öğrenme modları ve interaktif testler ile kelime dağarcığınızı geliştirin.
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default Settings;