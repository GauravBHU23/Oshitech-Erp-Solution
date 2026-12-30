import { config } from "../config.ts";
import { ErpApiService } from "./erpBaseService.ts";

/**
 * FastAPI Service (Port 8001)
 * Full 1:1 parity with DjangoApiService across all 56 ERP, Auth, Analytics,
 * Reports, Audit, Security & STRE endpoints.
 */
export class FastApiService extends ErpApiService {
  constructor(baseUrl: string = config.fastapiApiUrl) {
    super("fastapi", baseUrl, {
      feeStatusKey: "status_filter",
      auditFromKey: "from_",
      auditToKey: "to",
    });
  }
}

export const fastApiService = new FastApiService();
