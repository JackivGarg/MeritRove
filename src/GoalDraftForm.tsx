import { useState, type FormEvent } from "react";

import { roles } from "./data/roles";
import { loadGoalDraft, saveGoalDraft } from "./lib/storage";
import { RolePicker } from "./RolePicker";

export function GoalDraftForm() {
  const [draft] = useState(loadGoalDraft);
  const [roleId, setRoleId] = useState(() =>
    roles.find((role) => role.title.toLowerCase() === draft.targetRole.trim().toLowerCase())?.id ?? "",
  );
  const [feedback, setFeedback] = useState("");

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const targetRole = roles.find((role) => role.id === roleId)?.title;
    if (!targetRole) {
      setFeedback("Enter a target role before saving.");
      return;
    }
    setFeedback(saveGoalDraft({ targetRole })
      ? "Draft saved on this device."
      : "This browser couldn’t save your draft.");
  }

  return (
    <form onSubmit={save}>
      <label htmlFor="target-role">Target role</label>
      <div className="form-row">
        <RolePicker value={roleId} onChange={(value) => {
          setRoleId(value);
          setFeedback("");
        }} />
        <button type="submit">Save draft</button>
      </div>
      {feedback && <p role="status">{feedback}</p>}
    </form>
  );
}
