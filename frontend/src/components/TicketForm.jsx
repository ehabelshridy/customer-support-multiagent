import { useState } from "react";

const PRESETS = {
  "CUST-DEMO1": [
    {
      label: "Password reset",
      message: "I never received the password reset email, what should I do?",
    },
    {
      label: "Invoice status",
      message: "Can you tell me the status of invoice INV-DEMO-OVERDUE?",
    },
    {
      label: "Small refund (auto)",
      message: "I'd like a refund for order ORD-DEMO-SMALL, it wasn't what I expected.",
    },
    {
      label: "Large refund (needs approval)",
      message: "Please refund order ORD-DEMO-LARGE, I want to cancel this purchase.",
    },
    {
      label: "Ineligible refund",
      message: "I want a refund for order ORD-DEMO-INELIGIBLE.",
    },
  ],
  "CUST-DEMO2": [
    { label: "My refund", message: "Please refund order ORD-DEMO-OMAR." },
    { label: "Someone else's order", message: "Please refund order ORD-DEMO-SMALL." },
  ],
};

export default function TicketForm({ customerId, onSubmit, submitting }) {
  const [message, setMessage] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!message.trim()) return;
    onSubmit(message);
    setMessage("");
  };

  return (
    <form className="ticket-form" onSubmit={handleSubmit}>
      <div>
        <label className="field-label" htmlFor="message">
          Ticket message
        </label>
        <textarea
          id="message"
          className="field-textarea"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder="Describe the customer's issue..."
        />
      </div>

      <div className="presets">
        {(PRESETS[customerId] || []).map((p) => (
          <button
            key={p.label}
            type="button"
            className="preset-chip"
            onClick={() => setMessage(p.message)}
          >
            {p.label}
          </button>
        ))}
      </div>

      <button className="btn-primary" type="submit" disabled={submitting || !message.trim()}>
        {submitting ? "Routing..." : "Submit ticket"}
      </button>
    </form>
  );
}
