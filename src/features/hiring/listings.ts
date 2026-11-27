import type { RoleId } from "../../data/roles.ts";

export const sampleListings = {
  "campus-api": { title: "Backend intern", team: "Campus Tech Lab", roleId: "backend", brief: "Build and document APIs for student-facing campus tools." },
  "campus-web": { title: "Frontend intern", team: "Student Experience Studio", roleId: "frontend", brief: "Build accessible interfaces for campus services and events." },
  "campus-data": { title: "Data analyst intern", team: "Campus Insights Lab", roleId: "data", brief: "Analyse survey responses and explain what students need." },
} as const satisfies Record<string, { title: string; team: string; roleId: RoleId; brief: string }>;

export type ListingId = keyof typeof sampleListings;
export const listingIds = Object.keys(sampleListings) as ListingId[];
