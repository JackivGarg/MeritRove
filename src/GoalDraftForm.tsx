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
  const [showRoleError, setShowRoleError] = useState(false);
  const selectedRole = roles.find((role) => role.id === roleId);

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const targetRole = selectedRole?.title;
    if (!targetRole) {
      setShowRoleError(true);
      event.currentTarget.querySelector("select")?.focus();
      return;
    }
    setFeedback(saveGoalDraft({ targetRole })
      ? "Draft saved on this device."
      : "This browser couldn’t save your draft.");
  }

  return (
    <form onSubmit={save} noValidate>
      <label htmlFor="target-role">Target role</label>
      <div className="form-row">
        <RolePicker value={roleId} invalid={showRoleError} onChange={(value) => {
          setRoleId(value);
          setFeedback("");
          setShowRoleError(false);
        }} />
        <button type="submit">Save draft</button>
      </div>
      {showRoleError && <p className="goal-error" id="goal-error" role="alert">Choose a target role before saving.</p>}
      {selectedRole && (
        <div className="role-preview">
          <p>{selectedRole.description}</p>
          <p><strong>Skills to practise</strong> · {selectedRole.skills}</p>
        </div>
      )}
      {feedback && <p role="status">{feedback}</p>}
    </form>
  );
}
