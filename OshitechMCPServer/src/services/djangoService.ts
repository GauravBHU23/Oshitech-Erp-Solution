import { config } from "../config.ts";
import { ErpApiService } from "./erpBaseService.ts";

/**
 * Django API Service (Port 8000)
 * Full 1:1 parity with FastApiService across all 56 ERP, Auth, Analytics,
 * Reports, Audit, Security & STRE endpoints.
 */
export class DjangoApiService extends ErpApiService {
  constructor(baseUrl: string = config.djangoApiUrl) {
    super("django", baseUrl, {
      feeStatusKey: "status",
      auditFromKey: "from",
      auditToKey: "to",
    });
  }
}

export const djangoService = new DjangoApiService();
