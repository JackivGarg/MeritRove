import { useState, type FormEvent } from "react";

import { loadGoalDraft, saveGoalDraft } from "./lib/storage";

export function GoalDraftForm() {
  const [draft, setDraft] = useState(loadGoalDraft);
  const [feedback, setFeedback] = useState("");

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const targetRole = draft.targetRole.trim();
    if (!targetRole) {
      setFeedback("Enter a target role before saving.");
      return;
    }
    setDraft({ targetRole });
    setFeedback(saveGoalDraft({ targetRole })
      ? "Draft saved on this device."
      : "This browser couldn’t save your draft.");
  }

  return (
    <form onSubmit={save}>
      <label htmlFor="target-role">Target role</label>
      <div className="form-row">
        <input id="target-role" value={draft.targetRole} placeholder="e.g. Backend intern"
          required maxLength={80} onChange={(event) => {
            setDraft({ targetRole: event.target.value });
            setFeedback("");
          }} />
        <button type="submit">Save draft</button>
      </div>
      {feedback && <p role="status">{feedback}</p>}
    </form>
  );
}
