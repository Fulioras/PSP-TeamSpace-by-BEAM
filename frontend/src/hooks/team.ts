import { useOutletContext, useParams } from "react-router-dom";
import type { Team } from "../api/client";

export type TeamContext = { team: Team; isManager: boolean; isOwner: boolean };

export function useTeamContext(): TeamContext {
  return useOutletContext<TeamContext>();
}

export function useNumberParam(name: string): number {
  return Number(useParams()[name]);
}
