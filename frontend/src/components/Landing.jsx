import { useNavigate } from "react-router-dom";

export default function Landing() {
  const navigate = useNavigate();

  return (
    <div style={{
      height: "100vh",
      display: "flex",
      flexDirection: "column",
      justifyContent: "center",
      alignItems: "center",
      background: "linear-gradient(135deg,#667eea,#764ba2)",
      color: "white",
      textAlign: "center"
    }}>
      <h1>🚀 RAG Chatbot</h1>
      <p>Ask questions from your PDFs intelligently</p>

      <div style={{ marginTop: 20 }}>
        <button onClick={() => navigate("/login")} style={{ margin: 10 }}>
          Login
        </button>
        <button onClick={() => navigate("/signup")} style={{ margin: 10 }}>
          Signup
        </button>
      </div>

      <div style={{ marginTop: 30 }}>
        <p>✅ Multi PDF Support</p>
        <p>✅ Smart AI Explanation</p>
        <p>✅ Fallback LLM</p>
      </div>
    </div>
  );
}