import { roles } from "./data/roles";

interface RolePickerProps {
  value: string;
  invalid: boolean;
  onChange: (value: string) => void;
}

export function RolePicker({ value, invalid, onChange }: RolePickerProps) {
  return (
    <select id="target-role" value={value} required aria-invalid={invalid}
      aria-describedby={invalid ? "goal-error" : undefined}
      onChange={(event) => onChange(event.target.value)}>
      <option value="">Choose a role</option>
      {roles.map((role) => <option key={role.id} value={role.id}>{role.title}</option>)}
    </select>
  );
}
