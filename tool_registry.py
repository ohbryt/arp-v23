"""
ARP v23 - Tool Registry

Central registry of all available tools from v1-v22.
Leader agent uses this to route user requests.
"""

from typing import Dict, List, Any, Callable, Optional
from dataclasses import dataclass
from enum import Enum


class TaskType(Enum):
    """Task classification types"""
    RESEARCH = "research"           # Full research loop
    TARGET_DISCOVERY = "target_discovery"  # Target prioritization
    CANDIDATE_GENERATION = "candidate_generation"  # Generate candidates
    DE_NOVO = "de_novo"           # De novo molecule generation
    LITERATURE = "literature"     # Literature review
    SCREENING = "screening"        # Virtual screening
    ANALYSIS = "analysis"         # Analysis/scoring
    COMPARISON = "comparison"      # Compare across diseases
    EXPERIMENT = "experiment"      # Experiment design
    MEMORY = "memory"             # Workspace memory
    RL_REFINEMENT = "rl_refinement"  # RL-based refinement
    GENERAL = "general"            # General query


@dataclass
class ToolDefinition:
    """Definition of a single tool"""
    name: str
    module: str
    function: str
    description: str
    input_schema: Dict[str, Any]
    output_type: str
    version: str  # Which ARP version this comes from
    tags: List[str]
    requires: List[str] = None  # Other tools that may be needed
    
    def __post_init__(self):
        if self.requires is None:
            self.requires = []


class ToolRegistry:
    """
    Central registry of all available tools.
    
    Usage:
        registry = ToolRegistry()
        tools = registry.get_tools_for_task(TaskType.TARGET_DISCOVERY)
        tool = registry.get_tool("target_prioritization")
    """
    
    def __init__(self):
        self._tools: Dict[str, ToolDefinition] = {}
        self._task_mapping: Dict[TaskType, List[str]] = {}
        self._register_all_tools()
    
    def _register_all_tools(self):
        """Register all tools from v10-v22"""
        
        # ===== v22 Core Tools =====
        self._register_tool(ToolDefinition(
            name="target_prioritization",
            module="arp-v22.pipeline",
            function="run_pipeline",
            description="Run 3-engine pipeline: Disease → Target → Modality → Candidate",
            input_schema={
                "disease": "str: masld|sarcopenia|lung_fibrosis|heart_failure|cancer",
                "top_n": "int: number of targets (default 10)"
            },
            output_type="PipelineResult",
            version="v22",
            tags=["core", "target", "pipeline"],
        ))
        
        self._register_tool(ToolDefinition(
            name="modality_routing",
            module="arp-v22.core.modality_routing",
            function="ModalityRouter.route_target",
            description="Route target to appropriate modality (small_molecule, biologic, peptide, etc.)",
            input_schema={
                "target": "TargetDossier",
                "disease": "DiseaseType"
            },
            output_type="RoutingResult",
            version="v22",
            tags=["core", "modality"],
        ))
        
        self._register_tool(ToolDefinition(
            name="candidate_generation",
            module="arp-v22.core.candidate_engine",
            function="CandidateEngine.generate_candidates",
            description="Generate candidate compounds for a target",
            input_schema={
                "gene_name": "str: gene symbol",
                "disease": "str: disease name",
                "modality": "str: preferred modality"
            },
            output_type="CandidateRankingResult",
            version="v22",
            tags=["core", "candidate"],
        ))
        
        self._register_tool(ToolDefinition(
            name="virtual_screening",
            module="arp-v22.screening",
            function="run_screening",
            description="Virtual screening using QSAR or docking",
            input_schema={
                "method": "str: qsar|vina|consensus",
                "targets": "str: path to targets",
                "library": "str: path to compound library"
            },
            output_type="ScreeningHits",
            version="v22",
            tags=["screening", "qsar", "docking"],
        ))
        
        self._register_tool(ToolDefinition(
            name="literature_research",
            module="arp-v22.core.literature_integrator",
            function="LiteratureIntegrator.get_target_literature",
            description="Fetch literature from PubMed and ClinicalTrials.gov",
            input_schema={
                "gene_name": "str",
                "disease": "str",
                "max_articles": "int: default 10"
            },
            output_type="LiteratureResult",
            version="v22",
            tags=["literature", "pubmed"],
        ))
        
        self._register_tool(ToolDefinition(
            name="de_novo_generation",
            module="arp-v18",
            function="EnhancedDeNovoGenerator.generate",
            description="Generate novel molecules using de novo design",
            input_schema={
                "pathways": "list: biological pathways",
                "count": "int: number to generate"
            },
            output_type="MoleculeList",
            version="v18",
            tags=["de_novo", "generation"],
            requires=["target_prioritization"],  # May need target info first
        ))
        
        self._register_tool(ToolDefinition(
            name="workspace_memory",
            module="arp-v13.arp_niia",
            function="NIIA.remember",
            description="Store or recall information from workspace memory",
            input_schema={
                "action": "str: remember|recall|insights",
                "text": "str: for remember",
                "query": "str: for recall"
            },
            output_type="MemoryResult",
            version="v13",
            tags=["memory", "niiia"],
        ))
        
        self._register_tool(ToolDefinition(
            name="rl_refinement",
            module="arp-v12.cellfluxrl_refiner",
            function="CellFluxRLRefiner.refine",
            description="RL-based candidate refinement (7-dimension multi-reward)",
            input_schema={
                "candidates": "list: candidates to refine",
                "iterations": "int: RL iterations (default 20)"
            },
            output_type="RefinedCandidates",
            version="v12",
            tags=["rl", "refinement"],
            requires=["candidate_generation"],
        ))
        
        self._register_tool(ToolDefinition(
            name="pharmacophore_matching",
            module="arp-v10.pharmacophore_match",
            function="match_pharmacophore",
            description="Target-based pharmacophore matching",
            input_schema={
                "target": "str: target name",
                "library": "str: compound library"
            },
            output_type="PharmacophoreHits",
            version="v10",
            tags=["pharmacophore", "vs"],
        ))
        
        self._register_tool(ToolDefinition(
            name="kg_cot_reasoning",
            module="arp-v7",
            function="KGCoT.reason",
            description="Knowledge Graph Chain-of-Thought reasoning",
            input_schema={
                "hypothesis": "str",
                "evidence": "list"
            },
            output_type="ReasoningChain",
            version="v7",
            tags=["kg", "reasoning"],
        ))
        
        self._register_tool(ToolDefinition(
            name="autorun_batch",
            module="arp-v18.autorun50",
            function="run_batch",
            description="Run multiple iterations for statistical analysis",
            input_schema={
                "disease": "str",
                "n": "int: iterations (default 50)"
            },
            output_type="BatchResults",
            version="v18",
            tags=["batch", "statistics"],
        ))
        
        # ===== Task Mapping =====
        self._task_mapping = {
            TaskType.TARGET_DISCOVERY: ["target_prioritization", "modality_routing"],
            TaskType.CANDIDATE_GENERATION: ["candidate_generation"],
            TaskType.DE_NOVO: ["de_novo_generation"],
            TaskType.LITERATURE: ["literature_research", "workspace_memory"],
            TaskType.SCREENING: ["virtual_screening", "pharmacophore_matching"],
            TaskType.RESEARCH: ["target_prioritization", "literature_research", "candidate_generation"],
            TaskType.RL_REFINEMENT: ["rl_refinement"],
            TaskType.MEMORY: ["workspace_memory"],
        }
    
    def _register_tool(self, tool: ToolDefinition):
        """Register a single tool"""
        self._tools[tool.name] = tool
    
    def get_tool(self, name: str) -> Optional[ToolDefinition]:
        """Get tool by name"""
        return self._tools.get(name)
    
    def get_tools_for_task(self, task_type: TaskType) -> List[ToolDefinition]:
        """Get all tools for a task type"""
        tool_names = self._task_mapping.get(task_type, [])
        return [self._tools[name] for name in tool_names if name in self._tools]
    
    def get_all_tools(self) -> List[ToolDefinition]:
        """Get all registered tools"""
        return list(self._tools.values())
    
    def search_tools(self, query: str) -> List[ToolDefinition]:
        """Search tools by name or description"""
        query = query.lower()
        results = []
        for tool in self._tools.values():
            if (query in tool.name.lower() or 
                query in tool.description.lower() or
                any(query in tag for tag in tool.tags)):
                results.append(tool)
        return results
    
    def get_tool_graph(self) -> Dict[str, List[str]]:
        """Get dependency graph of tools"""
        graph = {}
        for name, tool in self._tools.items():
            graph[name] = tool.requires
        return graph


# Singleton instance
REGISTRY = ToolRegistry()


def get_registry() -> ToolRegistry:
    """Get the global tool registry"""
    return REGISTRY
