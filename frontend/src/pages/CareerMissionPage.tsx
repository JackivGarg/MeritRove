import { CareerMissionHub } from "../features/missions/CareerMissionHub";
import { navigate } from "../router";

export function CareerMissionPage() {
  return <CareerMissionHub onBack={() => navigate("career")} />;
}
