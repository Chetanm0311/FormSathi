import { useNavigate } from "react-router-dom";
import { FileText, Shield, Zap, Globe } from "lucide-react";
import { useAuthStore } from "../store/authStore";

const SERVICES = [
  { name: "Income Certificate", code: "INCOME_CERT", emoji: "💰", days: 15 },
  { name: "Caste Certificate", code: "CASTE_CERT", emoji: "📜", days: 45 },
  { name: "Non-Creamy Layer Certificate", code: "NCL_CERT", emoji: "✅", days: 21 },
];

const FEATURES = [
  {
    icon: <Zap className="text-saffron-500" size={24} />,
    title: "Conversational AI",
    desc: "Just describe what certificate you need in English, Hindi, or Marathi",
  },
  {
    icon: <FileText className="text-brand-600" size={24} />,
    title: "Document Intelligence",
    desc: "Upload documents and we extract information automatically using OCR",
  },
  {
    icon: <Shield className="text-green-600" size={24} />,
    title: "Official Rules Only",
    desc: "Eligibility is checked against official Maharashtra government rules",
  },
  {
    icon: <Globe className="text-purple-600" size={24} />,
    title: "Portal Guidance",
    desc: "Step-by-step guidance to submit on the official Aaple Sarkar portal",
  },
];

export default function LandingPage() {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuthStore();

  return (
    <div className="min-h-screen bg-gradient-to-b from-brand-900 to-brand-700">
      {/* Header */}
      <header className="max-w-6xl mx-auto px-6 py-6 flex items-center justify-between">
        <div className="flex items-center gap-2 text-white">
          <span className="text-3xl">🪔</span>
          <span className="text-2xl font-bold">FormSathi</span>
        </div>
        <button
          onClick={() => navigate(isAuthenticated ? "/app" : "/login")}
          className="bg-white text-brand-700 font-semibold px-5 py-2 rounded-lg hover:bg-brand-50 transition-colors"
        >
          {isAuthenticated ? "Dashboard" : "Get Started"}
        </button>
      </header>

      {/* Hero */}
      <section className="max-w-4xl mx-auto px-6 py-20 text-center text-white">
        <div className="inline-flex items-center gap-2 bg-white/10 rounded-full px-4 py-1.5 text-sm mb-6">
          <span className="w-2 h-2 bg-green-400 rounded-full animate-pulse" />
          Maharashtra Revenue Department — Aaple Sarkar
        </div>
        <h1 className="text-5xl font-bold leading-tight mb-6">
          Government certificates,
          <br />
          <span className="text-saffron-400">made simple</span>
        </h1>
        <p className="text-xl text-brand-100 mb-10 max-w-2xl mx-auto">
          FormSathi guides you through Income, Caste, and Non-Creamy Layer certificate applications
          using AI. Understand eligibility, prepare documents, and navigate the portal — in English,
          Hindi, or Marathi.
        </p>
        <div className="flex flex-col sm:flex-row gap-4 justify-center">
          <button
            onClick={() => navigate(isAuthenticated ? "/app/chat" : "/login")}
            className="bg-saffron-500 hover:bg-saffron-600 text-white font-semibold px-8 py-3 rounded-xl text-lg transition-colors"
          >
            Start Application →
          </button>
          <button
            onClick={() => navigate(isAuthenticated ? "/app" : "/login")}
            className="bg-white/10 hover:bg-white/20 text-white font-semibold px-8 py-3 rounded-xl text-lg transition-colors border border-white/20"
          >
            Learn More
          </button>
        </div>
      </section>

      {/* Services */}
      <section className="max-w-6xl mx-auto px-6 pb-16">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {SERVICES.map((svc) => (
            <div key={svc.code} className="bg-white/10 backdrop-blur-sm rounded-xl p-6 text-white border border-white/20">
              <div className="text-3xl mb-3">{svc.emoji}</div>
              <h3 className="font-semibold text-lg mb-1">{svc.name}</h3>
              <p className="text-brand-200 text-sm">
                Processing: {svc.days} working days
              </p>
              <div className="mt-3 inline-flex items-center gap-1 bg-green-500/20 text-green-200 text-xs px-2 py-0.5 rounded-full">
                Revenue Department
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Features */}
      <section className="bg-white py-20">
        <div className="max-w-6xl mx-auto px-6">
          <h2 className="text-3xl font-bold text-center text-gray-900 mb-12">
            How FormSathi helps
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8">
            {FEATURES.map((f) => (
              <div key={f.title} className="text-center">
                <div className="w-12 h-12 rounded-xl bg-gray-50 flex items-center justify-center mx-auto mb-4">
                  {f.icon}
                </div>
                <h3 className="font-semibold text-gray-900 mb-2">{f.title}</h3>
                <p className="text-gray-500 text-sm">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Disclaimer */}
      <footer className="bg-gray-900 text-gray-400 text-center py-8 text-sm px-6">
        <p>
          ⚠️ FormSathi is an AI-powered preparation assistant and is <strong>not</strong> the
          official government portal. Actual certificate applications must be submitted through{" "}
          <a
            href="https://aaplesarkar.mahaonline.gov.in/"
            className="text-brand-400 hover:underline"
            target="_blank"
            rel="noopener noreferrer"
          >
            Aaple Sarkar
          </a>
          .
        </p>
        <p className="mt-2">Kiroween 2026 Hackathon Project — Frankenstein Category</p>
      </footer>
    </div>
  );
}
