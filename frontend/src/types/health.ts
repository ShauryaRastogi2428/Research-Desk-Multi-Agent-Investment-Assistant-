export interface DatabaseHealth {
  status: "ok" | "unavailable";
  pgvector_enabled: boolean;
  detail: string;
}

export interface RedisHealth {
  status: "ok" | "unavailable";
  detail: string;
}

export interface ReadinessResponse {
  status: "ok" | "degraded";
  app_name: string;
  environment: string;
  version: string;
  timestamp: string;
  services: {
    database: DatabaseHealth;
    redis: RedisHealth;
  };
}
