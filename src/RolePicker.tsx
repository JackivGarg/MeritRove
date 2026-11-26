import { roles } from "./data/roles";

interface RolePickerProps {
  value: string;
  onChange: (value: string) => void;
}

export function RolePicker({ value, onChange }: RolePickerProps) {
  return (
    <select id="target-role" value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">Choose a role</option>
      {roles.map((role) => <option key={role.id} value={role.id}>{role.title}</option>)}
    </select>
  );
}
