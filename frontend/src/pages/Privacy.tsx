/** Privacy Policy — template page. */

import { Link } from "react-router-dom";
import "./LegalPages.css";

export default function Privacy() {
  return (
    <div className="legal-page">
      <nav className="legal-nav">
        <Link to="/" className="legal-logo">Marginalia</Link>
      </nav>

      <article className="legal-content">
        <header>
          <h1>Privacy Policy</h1>
          <p className="legal-notice">
            TEMPLATE: This is a template and does not constitute legal advice.
            Have it reviewed by a qualified attorney before publishing.
          </p>
          <p className="legal-updated">Last updated: November 2026</p>
        </header>

        <section>
          <h2>1. Information we collect</h2>
          <p>We collect only what is necessary to provide the service:</p>
          <ul>
            <li><strong>Account information:</strong> your email address and a securely hashed password.</li>
            <li><strong>Uploaded files:</strong> the PDF documents you choose to upload.</li>
            <li><strong>Processed data:</strong> text extracted from your PDFs, numerical embeddings computed from that text, and text chunks stored in a vector database.</li>
            <li><strong>Usage data:</strong> your questions and the AI-generated answers, stored as chat history.</li>
          </ul>
        </section>

        <section>
          <h2>2. How we use your data</h2>
          <p>Your data is used exclusively to provide the document Q&A service:</p>
          <ul>
            <li>PDF text is chunked and embedded to enable semantic search.</li>
            <li>When you ask a question, relevant text chunks are retrieved and sent to the configured LLM provider to generate an answer.</li>
            <li>Chat history is stored so you can review past conversations.</li>
          </ul>
          <p>We do not sell your data, use it for advertising, or train AI models on it.</p>
        </section>

        <section>
          <h2>3. Third-party data processing</h2>
          <p>
            When answering questions, portions of your document text and your
            questions are sent to the LLM provider configured by the instance
            operator (e.g., OpenAI API, Anthropic API). Refer to the relevant
            provider's privacy policy for their data handling practices.
          </p>
          <p>
            If the embedding provider is set to "local," document text is embedded
            on-server and not sent to any third party for indexing purposes.
          </p>
        </section>

        <section>
          <h2>4. Data isolation</h2>
          <p>
            Each user's documents, embeddings, and chat history are isolated. You
            can only access your own data. The vector store uses per-user
            collections to prevent cross-user data leakage.
          </p>
        </section>

        <section>
          <h2>5. Data retention and deletion</h2>
          <p>
            You may delete individual documents at any time through the app.
            Deletion removes the file, its text chunks, and its vector embeddings.
            To delete your entire account and all associated data, contact the
            instance administrator.
          </p>
        </section>

        <section>
          <h2>6. Security</h2>
          <p>
            Passwords are hashed with bcrypt. Sessions use signed HTTP-only cookies.
            File uploads are validated for type and size. However, no system is
            perfectly secure, and you use the service at your own risk.
          </p>
        </section>

        <section>
          <h2>7. Changes</h2>
          <p>
            We may update this policy. Material changes will be noted with an
            updated date at the top of this page.
          </p>
        </section>
      </article>

      <footer className="legal-footer">
        <Link to="/terms">Terms of Service</Link>
        <span>·</span>
        <Link to="/">Home</Link>
      </footer>
    </div>
  );
}
