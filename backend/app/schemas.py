from typing import Any

from pydantic import BaseModel, Field


class AssistRequest(BaseModel):
    selectedText: str = Field(..., min_length=1, description="Text selected by the user.")
    formId: str = Field("contract-management", description="Current form id.")
    fieldName: str = Field(..., description="Current form field name.")
    formName: str = Field(..., description="Current form name.")
    workflowNode: str = Field(..., description="Current workflow node.")
    formData: dict[str, Any] = Field(default_factory=dict, description="Current form values.")
    contextKind: str = Field("form-field", description="Selection context kind.")
    contextConfidence: float = Field(1.0, description="Selection context confidence.")


class AddFormSopRequest(BaseModel):
    formId: str = Field(..., min_length=1, max_length=128, description="Jiandaoyun form id.")
    formName: str = Field(..., min_length=1, max_length=120, description="Form name.")
    sopMarkdown: str = Field(..., min_length=1, description="SOP Markdown content.")
    relationEnabled: bool = Field(
        False,
        description="Whether to enable cross-form relation parsing. New forms default to false.",
    )
    overwrite: bool = Field(False, description="Whether to overwrite an existing dynamic form.")


class AddFormSopResponse(BaseModel):
    formId: str
    formName: str
    sopSource: str
    chunkCount: int
    relationEnabled: bool
    persisted: bool = True


class SourceChunk(BaseModel):
    id: str
    title: str
    source: str
    score: float
    content: str
    formId: str = ""


class FormFieldMapping(BaseModel):
    currentField: str
    targetField: str
    relation: str = ""
    explanation: str = ""


class CrossFormRule(BaseModel):
    relationId: str
    targetFormId: str
    targetFormName: str
    ruleId: str
    rule: str
    relationReason: str = ""
    relationType: str = ""
    currentFields: list[str] = Field(default_factory=list)
    targetFields: list[str] = Field(default_factory=list)
    fieldMappings: list[FormFieldMapping] = Field(default_factory=list)
    matchedRecordId: str = ""
    matchedRecordName: str = ""


class RelatedFormRecord(BaseModel):
    relationId: str
    formId: str
    formName: str
    recordId: str
    displayName: str
    submittedAt: str
    data: dict[str, Any]


class HistoricalFormRecord(BaseModel):
    formId: str
    formName: str
    recordId: str
    displayName: str
    submittedAt: str
    data: dict[str, Any]


class SopDocumentChunk(BaseModel):
    id: str
    title: str
    source: str
    level: int
    content: str


class SopDocumentResponse(BaseModel):
    formId: str
    formName: str
    source: str
    chunks: list[SopDocumentChunk]


class AssistResponse(BaseModel):
    fillLogic: str
    warnings: list[str]
    sourceChunks: list[SourceChunk]
    crossFormRules: list[CrossFormRule] = Field(default_factory=list)
    relatedFormRecords: list[RelatedFormRecord] = Field(default_factory=list)
    historicalFormRecords: list[HistoricalFormRecord] = Field(default_factory=list)
    confidence: float
    answer: str = ""
    query: str = ""
    retrievalProvider: str = "local"
    generationProvider: str = "rule"
