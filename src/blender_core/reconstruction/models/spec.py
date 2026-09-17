import json
from pydantic import BaseModel, Field
from blender_core.reconstruction.models.evidence import EvidenceLedger
from blender_core.reconstruction.models.geometry import GeometrySpec
from blender_core.reconstruction.models.execution import RenderContract, ValidationConfig, ExecutionStatus

class ReconstructionSpec(BaseModel):
    spec_id: str
    evidence: EvidenceLedger = Field(default_factory=EvidenceLedger)
    geometry: GeometrySpec = Field(default_factory=GeometrySpec)
    render_contract: RenderContract = Field(default_factory=RenderContract)
    validation_config: ValidationConfig = Field(default_factory=ValidationConfig)
    status: ExecutionStatus = Field(default_factory=ExecutionStatus)

    def to_json(self, path: str):
        with open(path, 'w') as f:
            f.write(self.model_dump_json(indent=2))

    @classmethod
    def from_json(cls, path: str) -> 'ReconstructionSpec':
        with open(path, 'r') as f:
            data = json.load(f)
        return cls(**data)
