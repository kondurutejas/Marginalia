/** Landing page — 3D scroll experience + product sections + live demo area. */

import { Component, Suspense, lazy, useState, useEffect, useRef, type ReactNode } from "react";
import { Link } from "react-router-dom";
import "./Landing.css";

const ScrollScene = lazy(() => import("@/three/ScrollScene"));

class SceneErrorBoundary extends Component<
  { fallback: ReactNode; children: ReactNode },
  { hasError: boolean }
> {
  state = { hasError: false };
  static getDerivedStateFromError() {
    return { hasError: true };
  }
  render() {
    return this.state.hasError ? this.props.fallback : this.props.children;
  }
}

function useSupportsWebGL(): boolean | null {
  const [supports, setSupports] = useState<boolean | null>(null);
  useEffect(() => {
    try {
      const canvas = document.createElement("canvas");
      const gl = canvas.getContext("webgl2") || canvas.getContext("webgl");
      setSupports(!!gl);
    } catch {
      setSupports(false);
    }
  }, []);
  return supports;
}

function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mq.matches);
    const handler = (e: MediaQueryListEvent) => setReduced(e.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);
  return reduced;
}

function useScrollProgressBar(ref: React.RefObject<HTMLDivElement | null>) {
  useEffect(() => {
    let ticking = false;
    const onScroll = () => {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(() => {
        const scrollTop = window.scrollY;
        const docHeight = document.documentElement.scrollHeight - window.innerHeight;
        const pct = docHeight > 0 ? Math.min(1, scrollTop / docHeight) : 0;
        if (ref.current) {
          ref.current.style.transform = `scaleX(${pct})`;
        }
        ticking = false;
      });
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, [ref]);
}

export default function Landing() {
  const supportsWebGL = useSupportsWebGL();
  const reducedMotion = useReducedMotion();
  const progressRef = useRef<HTMLDivElement>(null);
  useScrollProgressBar(progressRef);
  const show3D = supportsWebGL === true && !reducedMotion;

  const staticHero = (
    <div className="static-hero">
      <div className="static-hero-inner">
        <h1>Your research papers, searchable.</h1>
        <p>
          Upload lecture notes, papers, and syllabi. Ask questions in
          plain English. Get answers with page-level citations from
          your own reading.
        </p>
        <Link to="/register" className="btn btn-primary btn-lg">
          Start reading smarter
        </Link>
      </div>
    </div>
  );

  return (
    <div className="landing">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      {/* ── Nav ─────────────────────────────── */}
      <nav className="landing-nav" aria-label="Landing navigation">
        <div
          ref={progressRef}
          className="scroll-progress-bar"
          role="progressbar"
          aria-label="Page scroll progress"
          aria-valuemin={0}
          aria-valuemax={100}
        />
        <span className="landing-nav-logo">Marginalia</span>
        <div className="landing-nav-links">
          <Link to="/login" className="btn btn-ghost">Sign in</Link>
          <Link to="/register" className="btn btn-primary">Get started</Link>
        </div>
      </nav>

      {/* ── 3D scroll hero ──────────────────── */}
      <div className={show3D ? "scroll-hero" : "static-hero-wrapper"} aria-hidden={show3D}>
        {show3D ? (
          <SceneErrorBoundary fallback={staticHero}>
            <Suspense
              fallback={
                <div className="scene-loading">
                  <div className="skeleton" style={{ width: "100%", height: "100%" }} />
                </div>
              }
            >
              <ScrollScene />
            </Suspense>
          </SceneErrorBoundary>
        ) : (
          staticHero
        )}
      </div>

      {/* ── Main content ────────────────────── */}
      <main id="main-content">
        {/* How it works */}
        <section className="landing-section how-it-works">
          <div className="section-inner">
            <h2 className="section-heading">How Marginalia works</h2>
            <div className="steps-grid">
              <div className="step">
                <span className="step-number" aria-hidden="true">1</span>
                <h3>Upload your documents</h3>
                <p>
                  Drop any PDF. Marginalia extracts the text page by page,
                  splits it into searchable passages, and indexes them.
                  Scanned pages without OCR text are flagged automatically.
                </p>
              </div>
              <div className="step">
                <span className="step-number" aria-hidden="true">2</span>
                <h3>Ask a question</h3>
                <p>
                  Write your question in plain English. The system searches
                  your documents with both keyword and semantic matching,
                  then picks the most relevant passages.
                </p>
              </div>
              <div className="step">
                <span className="step-number" aria-hidden="true">3</span>
                <h3>Read the cited answer</h3>
                <p>
                  You get a clear answer drawn only from your documents.
                  Every claim cites the source file and page number. If the
                  documents do not contain an answer, the system says so.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* What sets it apart */}
        <section className="landing-section apart-section">
          <div className="section-inner apart-grid">
            <div className="apart-text">
              <h2 className="section-heading">Built for honest answers</h2>
              <p>
                Most AI tools will make something up if they do not know.
                Marginalia is designed to stay within the boundaries of
                your uploaded material. It retrieves the specific passages
                that inform the answer and shows you exactly where they
                came from.
              </p>
              <p>
                Every answer includes citations with file name and page
                number. No outside knowledge, no hallucinations, no guesses.
              </p>
            </div>
            <div className="apart-details">
              <div className="detail-item">
                <h4>Hybrid retrieval</h4>
                <p>Keyword search and semantic vectors, combined with reciprocal rank fusion for better recall.</p>
              </div>
              <div className="detail-item">
                <h4>Page-level citations</h4>
                <p>Every claim maps back to a specific page in a specific file. Click to see the source passage.</p>
              </div>
              <div className="detail-item">
                <h4>Your data, isolated</h4>
                <p>Each account has its own vector index. Documents, chats, and embeddings are never shared between users.</p>
              </div>
            </div>
          </div>
        </section>

        {/* Footer */}
        <footer className="landing-footer">
          <div className="footer-inner">
            <span className="footer-logo">Marginalia</span>
            <div className="footer-links">
              <Link to="/terms">Terms</Link>
              <Link to="/privacy">Privacy</Link>
              <Link to="/register">Get started</Link>
            </div>
          </div>
        </footer>
      </main>
    </div>
  );
}
