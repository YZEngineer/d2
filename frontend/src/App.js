import { useState, useEffect } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import axios from "axios";
import Dashboard from "./pages/Dashboard";
import Learn from "./pages/Learn";
import Test from "./pages/Test";
import Starred from "./pages/Starred";
import Settings from "./pages/Settings";
import { Toaster } from "@/components/ui/sonner";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

export { API };

function App() {
  const [settings, setSettings] = useState({
    tts_enabled: true,
    theme: "modern"
  });

  useEffect(() => {
    fetchSettings();
    initializeDatabase();
  }, []);

  const fetchSettings = async () => {
    try {
      const response = await axios.get(`${API}/settings`);
      setSettings(response.data);
    } catch (e) {
      console.error("Error fetching settings:", e);
    }
  };

  const initializeDatabase = async () => {
    try {
      await axios.post(`${API}/init-database`);
    } catch (e) {
      console.error("Error initializing database:", e);
    }
  };

  return (
    <div className={`App theme-${settings.theme}`}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/learn" element={<Learn settings={settings} />} />
          <Route path="/test" element={<Test settings={settings} />} />
          <Route path="/starred" element={<Starred settings={settings} />} />
          <Route path="/settings" element={<Settings settings={settings} setSettings={setSettings} />} />
        </Routes>
      </BrowserRouter>
      <Toaster />
    </div>
  );
}

export default App;