import { apiRequest } from "./httpClient";
import type {
  ForecastResponse,
  Intervention,
  OpeningBalance,
  PredictionsResponse,
  RecommendationsResponse,
  RisksResponse,
  SimulateResponse,
} from "../types/api";

export const getOpeningBalance = () => apiRequest<OpeningBalance>("/opening-balance");

export const setOpeningBalance = (amount: number) =>
  apiRequest<OpeningBalance>("/opening-balance", {
    method: "PUT",
    body: JSON.stringify({ amount }),
  });

export const getForecast = (days = 30, usePredictions = false) =>
  apiRequest<ForecastResponse>(`/forecast?days=${encodeURIComponent(days)}&use_predictions=${usePredictions}`);

export const getRisks = (days = 30) =>
  apiRequest<RisksResponse>(`/risks?days=${encodeURIComponent(days)}`);

export const runSimulation = (days: number, interventions: Intervention[], usePredictions = false) =>
  apiRequest<SimulateResponse>("/simulate", {
    method: "POST",
    body: JSON.stringify({ days, interventions, usePredictions }),
  });

export const getRecommendations = (days = 30) =>
  apiRequest<RecommendationsResponse>(`/recommendations?days=${encodeURIComponent(days)}`);

export const getPredictions = () => apiRequest<PredictionsResponse>("/predictions");
