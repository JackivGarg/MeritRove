import { useState, type FormEvent } from "react";

import { roles } from "./data/roles";
import { loadCareerGoal, saveCareerGoal } from "./lib/storage";
import { RolePicker } from "./RolePicker";

export function GoalDraftForm() {
  const [savedRoleId, setSavedRoleId] = useState(loadCareerGoal);
  const [roleId, setRoleId] = useState<string>(savedRoleId ?? "");
  const [feedback, setFeedback] = useState("");
  const [showRoleError, setShowRoleError] = useState(false);
  const selectedRole = roles.find((role) => role.id === roleId);

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedRole) {
      setShowRoleError(true);
      event.currentTarget.querySelector("select")?.focus();
      return;
    }
    if (saveCareerGoal(selectedRole.id)) {
      setSavedRoleId(selectedRole.id);
      setFeedback("Career goal saved on this device.");
    } else {
      setFeedback("This browser couldn’t save your career goal.");
    }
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
        <button type="submit">Save goal</button>
      </div>
      {showRoleError && <p className="goal-error" id="goal-error" role="alert">Choose a target role before saving.</p>}
      {savedRoleId && (
        <p className="saved-goal">Saved goal: {roles.find((role) => role.id === savedRoleId)?.title}</p>
      )}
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
