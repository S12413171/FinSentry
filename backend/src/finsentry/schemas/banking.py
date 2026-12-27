"""Typed response contracts for Phase 4 customer and operator APIs."""
from datetime import datetime
from pydantic import BaseModel, ConfigDict

class LoginResponse(BaseModel): access_token:str; token_type:str; expires_in:int; role:str
class LogoutResponse(BaseModel): status:str
class CurrentUserResponse(BaseModel): username:str; role:str
class AccountResponse(BaseModel): account_id:str; balance_minor:int; currency:str
class AccountListResponse(BaseModel): accounts:list[AccountResponse]
class TransactionResponse(BaseModel): amount_minor:int; type:str; reference:str; created_at:datetime
class TransactionListResponse(BaseModel): transactions:list[TransactionResponse]
class TransferPreparationResponse(BaseModel): transfer_id:str; source_account:str; destination_account:str; amount_minor:int; status:str; expires_at:datetime; simulated:bool
class TransferConfirmationResponse(BaseModel): transfer_id:str; status:str; amount_minor:int; simulated:bool
class GrievanceResponse(BaseModel): reference:str; status:str; category:str|None=None; escalated:bool; simulated:bool|None=None
class GrievanceListResponse(BaseModel): grievances:list[GrievanceResponse]
class GrievanceHistoryResponse(BaseModel): status:str; changed_at:datetime; actor:str
class OperatorGrievanceDetailResponse(BaseModel): reference:str; category:str; description:str; status:str; escalated:bool; account_id:str|None; status_history:list[GrievanceHistoryResponse]
class OperatorGrievanceListItem(BaseModel): reference:str; status:str; category:str; escalated:bool; created_at:datetime
class OperatorGrievanceListResponse(BaseModel): grievances:list[OperatorGrievanceListItem]
class GuardrailEventResponse(BaseModel): request_id:str; direction:str; decision:str; policy_version:str; policy_ids:list[str]; created_at:datetime
class GuardrailEventListResponse(BaseModel): events:list[GuardrailEventResponse]
class OperatorAuditEventResponse(BaseModel): event_id:str; event_type:str; occurred_at:datetime; reference_id:str|None=None; status:str|None=None; actor:str
class OperatorAuditEventListResponse(BaseModel): events:list[OperatorAuditEventResponse]
class ProductResponse(BaseModel): id:str; name:str; kind:str; tenure_min_months:int; tenure_max_months:int; customer_category:str; annual_rate_percent:str; compounding_frequency:int; provenance:str; effective_date:str; review_date:str; source:str
class ProductListResponse(BaseModel): products:list[ProductResponse]
