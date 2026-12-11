import { Alert, Button, icons } from "../../components";
import { maskEmail } from "../format";
import { GateBoard, Standalone } from "../shared/Standalone";

export interface S23AccountNotAllowedProps {
  /** The Google account used. Shown partly masked; nothing about the allow-list is revealed. */
  email: string;
  onUseAnotherAccount?: () => void;
}

/** S23 Account not allowed (WIREFRAMES §1): a Google account that is not invited. */
export function S23AccountNotAllowed({ email, onUseAnotherAccount }: S23AccountNotAllowedProps) {
  return (
    <Standalone
      title="This account isn't invited"
      board={<GateBoard />}
      actions={
        <Button variant="primary" icon={icons.signIn} onClick={onUseAnotherAccount}>
          Sign in with a different account
        </Button>
      }
    >
      <Alert tone="info">You signed in as {maskEmail(email)}.</Alert>
      <p className="screen-muted">ONEBE is open to invited accounts only. An Admin on your team can invite you.</p>
    </Standalone>
  );
}
