import { CareerMissionHub } from "../features/missions/CareerMissionHub";
import { hashParams, navigate } from "../router";

export function CareerMissionPage({ onAddToCard }: { onAddToCard: (id: number) => void }) {
  return <CareerMissionHub initialTask={hashParams().get("task")} onAddToCard={onAddToCard} onBack={() => navigate("career")} />;
}
