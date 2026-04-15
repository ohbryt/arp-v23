"""
ARP v23 - Leader Agent

Main agent that classifies user intent and routes to appropriate tools.
"""

import json
import re
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field

try:
    from .tool_registry import (
        ToolRegistry, 
        ToolDefinition, 
        TaskType, 
        get_registry
    )
except ImportError:
    from tool_registry import (
        ToolRegistry, 
        ToolDefinition, 
        TaskType, 
        get_registry
    )


@dataclass
class ConversationContext:
    """Maintains conversation state"""
    current_disease: Optional[str] = None
    current_target: Optional[str] = None
    current_candidates: List[Any] = field(default_factory=list)
    last_results: Dict[str, Any] = field(default_factory=dict)
    conversation_history: List[Dict] = field(default_factory=list)


@dataclass
class ExecutionPlan:
    """Plan for executing tasks"""
    task_type: TaskType
    tools: List[ToolDefinition]
    parameters: Dict[str, Any]
    mode: str = "single"  # single, sequential, parallel


class LeaderAgent:
    """
    Unified leader agent for ARP v23.
    
    Classifies user intent and routes to appropriate tools from v10-v22.
    
    Usage:
        agent = LeaderAgent()
        response = agent.process("MASLD에서 타겟후보 찾아줘")
    """
    
    # Korean + English keyword patterns for intent classification
    INTENT_PATTERNS = {
        TaskType.TARGET_DISCOVERY: [
            # Korean
            r"타겟\s*(후보|찾|발견)", r"靶點.*발견", r"질병.*타겟",
            r"(\w+).*(후보|target|candidate)",
            # English
            r"find.*target", r"discover.*target", r"target.*candidates",
            r"prioritize.*target", r"target.*discovery",
        ],
        TaskType.CANDIDATE_GENERATION: [
            r"후보.*생성", r"후보.*찾아", r"후보.*평가",
            r"find.*candidate", r"generate.*candidates",
        ],
        TaskType.DE_NOVO: [
            r"de\s*novo", r"新生", r"분자.*생성", r"합성.*후보",
            r"generate.*molecule", r"de\s*novo.*design",
        ],
        TaskType.LITERATURE: [
            r"문헌", r"literature", r"논문", r"paper", r"리뷰",
            r"research.*paper", r"paper.*review",
        ],
        TaskType.SCREENING: [
            r"screening", r"스크리닝", r"가소화", r"virt.*screen",
            r"QSAR", r"docking",
        ],
        TaskType.RESEARCH: [
            r"연구해", r"research", r"조사.*실시", r"full.*research",
            r"literature.*review",
        ],
        TaskType.COMPARISON: [
            r"비교", r"compare", r"대.*비", r".*vs.*",
            r"comparison.*disease",
        ],
        TaskType.EXPERIMENT: [
            r"실험.*설계", r"protocol", r"experiment.*design",
            r"validate.*target",
        ],
        TaskType.ANALYSIS: [
            r"분석", r"analyze", r"평가", r"score",
            r"analysis.*target", r"evaluate",
        ],
        TaskType.MEMORY: [
            r"기억", r"memory", r"이전.*결과",
            r"remember.*this", r"what.*did.*we",
        ],
    }
    
    # Entity extraction patterns
    DISEASE_PATTERNS = {
        "masld": [r"masld", r"MASLD", r"간.*비만", r"지방간", r"NAFLD", r"MASH"],
        "sarcopenia": [r"sarcopenia", r" Sarkopenie", r"근감소", r"근육.*손실"],
        "lung_fibrosis": [r"lung.*fibrosis", r"폐.*섬유", r"fibrosing.*lung"],
        "heart_failure": [r"heart.*failure", r"심부전", r"HF", r"HFrEF", r"HFpEF"],
        "cancer": [r"cancer", r"암", r"종양", r"NSCLC", r"carcinoma", r"oncology"],
    }
    
    def __init__(self, registry: Optional[ToolRegistry] = None):
        self.registry = registry or get_registry()
        self.context = ConversationContext()
        self._load_context()
    
    def process(self, user_message: str) -> str:
        """
        Main entry point. Classify intent and route to appropriate tools.
        
        Args:
            user_message: User's natural language request
            
        Returns:
            Formatted response with results
        """
        # 1. Classify intent
        task_type = self._classify_intent(user_message)
        
        # 2. Extract entities (disease, genes, etc.)
        entities = self._extract_entities(user_message)
        
        # 3. Update context
        if entities.get("disease"):
            self.context.current_disease = entities["disease"]
        
        # 4. Plan execution
        plan = self._plan_execution(task_type, entities, user_message)
        
        # 5. Execute
        results = self._execute_plan(plan)
        
        # 6. Synthesize response
        response = self._synthesize(task_type, entities, results, user_message)
        
        # 7. Update context
        self.context.conversation_history.append({
            "message": user_message,
            "task_type": task_type.value,
            "entities": entities,
            "results_summary": self._summarize_results(results),
        })
        self._save_context()
        
        return response
    
    def _classify_intent(self, message: str) -> TaskType:
        """Classify user intent from message"""
        message_lower = message.lower()
        
        for task_type, patterns in self.INTENT_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, message_lower, re.IGNORECASE):
                    return task_type
        
        return TaskType.GENERAL
    
    def _extract_entities(self, message: str) -> Dict[str, Any]:
        """Extract diseases, genes, compounds from message"""
        entities = {
            "disease": None,
            "genes": [],
            "compounds": [],
            "numerics": {},
        }
        
        # Extract disease
        message_lower = message.lower()
        for disease, patterns in self.DISEASE_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, message_lower, re.IGNORECASE):
                    entities["disease"] = disease
                    break
        
        # Extract numbers
        numbers = re.findall(r'\d+', message)
        for num in numbers:
            entities["numerics"][num] = int(num)
        
        # Use context disease if not found in message
        if not entities["disease"] and self.context.current_disease:
            entities["disease"] = self.context.current_disease
        
        return entities
    
    def _plan_execution(
        self, 
        task_type: TaskType, 
        entities: Dict[str, Any],
        message: str
    ) -> ExecutionPlan:
        """Create execution plan based on task type"""
        
        tools = self.registry.get_tools_for_task(task_type)
        
        # Determine execution mode
        mode = "single"
        if "동시" in message or "parallel" in message.lower():
            mode = "parallel"
        elif len(tools) > 1:
            mode = "sequential"
        
        # Build parameters
        params = {}
        if entities.get("disease"):
            params["disease"] = entities["disease"]
        if entities.get("numerics", {}).get("10"):
            params["top_n"] = entities["numerics"].get("10", 10)
        
        # Default parameters
        if task_type == TaskType.TARGET_DISCOVERY:
            params.setdefault("top_n", params.get("top_n", 10))
        elif task_type == TaskType.DE_NOVO:
            params.setdefault("count", params.get("count", 10))
        
        return ExecutionPlan(
            task_type=task_type,
            tools=tools,
            parameters=params,
            mode=mode,
        )
    
    def _execute_plan(self, plan: ExecutionPlan) -> Dict[str, Any]:
        """Execute the planned tools"""
        results = {}
        
        if plan.mode == "single" and plan.tools:
            tool = plan.tools[0]
            results = self._execute_tool(tool, plan.parameters)
        elif plan.mode == "sequential":
            for tool in plan.tools:
                tool_results = self._execute_tool(tool, plan.parameters)
                results[tool.name] = tool_results
                # Update params with results for next tool
                plan.parameters = self._update_params_from_results(plan.parameters, tool_results)
        elif plan.mode == "parallel":
            # Would use concurrent execution
            for tool in plan.tools:
                results[tool.name] = self._execute_tool(tool, plan.parameters)
        
        return results
    
    def _execute_tool(self, tool: ToolDefinition, params: Dict[str, Any]) -> Any:
        """Execute a single tool by loading the module file directly"""
        try:
            import importlib.util
            import sys
            import os
            
            module_name = tool.module  # e.g., 'arp-v22.pipeline'
            parts = module_name.split('.')
            
            if len(parts) == 2:
                base_name, file_name = parts  # e.g., 'arp-v22', 'pipeline'
                workspace_path = '/Users/ocm/.openclaw/workspace'
                module_dir = f"{workspace_path}/{base_name}"
                module_file = f"{module_dir}/{file_name}.py"
                
                if not os.path.exists(module_file):
                    return {"success": False, "error": f"Module file not found: {module_file}"}
                
                # Load module from file
                spec = importlib.util.spec_from_file_location(file_name, module_file)
                if spec is None or spec.loader is None:
                    return {"success": False, "error": f"Cannot load module: {module_file}"}
                
                # Create fresh module and execute
                module = importlib.util.module_from_spec(spec)
                
                # Add module_dir to sys.path temporarily for imports within the module
                old_path = sys.path.copy()
                if module_dir not in sys.path:
                    sys.path.insert(0, module_dir)
                
                try:
                    spec.loader.exec_module(module)
                finally:
                    sys.path[:] = old_path
                
                func = getattr(module, tool.function, None)
                if func is None:
                    return {"success": False, "error": f"Function {tool.function} not found in {module_file}"}
                
                result = func(**params)
                return {"success": True, "data": result}
            else:
                # Handle single part modules (arp-v7, etc.)
                base_name = parts[0]
                workspace_path = '/Users/ocm/.openclaw/workspace'
                module_dir = f"{workspace_path}/{base_name}"
                
                if os.path.isdir(module_dir):
                    # It's a package
                    old_path = sys.path.copy()
                    if workspace_path not in sys.path:
                        sys.path.insert(0, workspace_path)
                    try:
                        module = __import__(module_name, fromlist=[''])
                        func = getattr(module, tool.function, None)
                        if func:
                            result = func(**params)
                            return {"success": True, "data": result}
                        else:
                            return {"success": False, "error": f"Function {tool.function} not found"}
                    finally:
                        sys.path[:] = old_path
                else:
                    return {"success": False, "error": f"Module not found: {module_name}"}
        
        except Exception as e:
            import traceback
            return {"success": False, "error": str(e), "traceback": traceback.format_exc()}
    
    def _update_params_from_results(
        self, 
        params: Dict[str, Any], 
        results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Update execution params based on previous results"""
        if not results.get("success"):
            return params
        
        data = results.get("data", {})
        
        # If we have targets, add to params for next step
        if hasattr(data, "targets"):
            params["targets"] = data.targets
        elif isinstance(data, dict) and "targets" in data:
            params["targets"] = data["targets"]
        
        return params
    
    def _summarize_results(self, results: Dict[str, Any]) -> str:
        """Create a summary of results for context"""
        if isinstance(results, dict) and "success" in results:
            if results["success"]:
                return f"Success with data type: {type(results.get('data')).__name__}"
            else:
                return f"Error: {results.get('error', 'Unknown')}"
        return str(type(results))
    
    def _synthesize(
        self, 
        task_type: TaskType, 
        entities: Dict[str, Any],
        results: Dict[str, Any],
        message: str
    ) -> str:
        """Synthesize results into a coherent response"""
        
        if not results:
            return "No results generated. Please try a different query."
        
        # Check for errors first (single mode)
        if isinstance(results, dict):
            if "success" in results and not results.get("success", True):
                return f"❌ Error: {results.get('error', 'Unknown error')}"
            
            # Check if this is single-mode result (has 'data' key directly)
            if "data" in results:
                data = results["data"]
            # Otherwise, look for the first successful tool result
            elif "target_prioritization" in results:
                data = results["target_prioritization"].get("data", results)
            elif "literature_research" in results:
                data = results["literature_research"].get("data", results)
            elif "de_novo_generation" in results:
                data = results["de_novo_generation"].get("data", results)
            else:
                data = results
        else:
            data = results
        
        # Format based on task type
        if task_type == TaskType.TARGET_DISCOVERY:
            return self._format_target_results(data, entities)
        elif task_type == TaskType.LITERATURE:
            return self._format_literature_results(data, entities)
        elif task_type == TaskType.DE_NOVO:
            return self._format_denovo_results(data, entities)
        else:
            return self._format_generic_results(data)
    
    def _format_target_results(self, data: Any, entities: Dict) -> str:
        """Format target discovery results"""
        disease = entities.get("disease", "unknown")
        
        output = f"🎯 **{disease.upper()} Target Discovery Results**\n\n"
        
        if hasattr(data, "targets"):
            targets = data.targets
        elif isinstance(data, dict) and "targets" in data:
            targets = data["targets"]
        else:
            targets = []
        
        for i, t in enumerate(targets[:10], 1):
            gene = getattr(t, "gene_name", str(t)) if not isinstance(t, str) else t
            score = getattr(t, "priority_score", "N/A") if not isinstance(t, str) else "N/A"
            if isinstance(score, float):
                score = f"{score:.3f}"
            output += f"{i}. **{gene}** (score: {score})\n"
        
        return output
    
    def _format_literature_results(self, data: Any, entities: Dict) -> str:
        """Format literature results"""
        output = f"📚 **Literature Review**\n\n"
        
        if hasattr(data, "articles"):
            articles = data.articles
        elif isinstance(data, dict):
            articles = data.get("articles", [])
        else:
            articles = []
        
        output += f"Found {len(articles)} articles\n\n"
        
        for article in articles[:5]:
            title = article.get("title", "Unknown")
            output += f"- {title}\n"
        
        return output
    
    def _format_denovo_results(self, data: Any, entities: Dict) -> str:
        """Format de novo generation results"""
        output = f"🧬 **De Novo Molecule Generation**\n\n"
        
        if hasattr(data, "molecules"):
            molecules = data.molecules
        elif isinstance(data, list):
            molecules = data
        else:
            molecules = []
        
        output += f"Generated {len(molecules)} molecules\n\n"
        
        for mol in molecules[:5]:
            if isinstance(mol, dict):
                name = mol.get("name", mol.get("smiles", "Unknown"))
            else:
                name = str(mol)
            output += f"- {name}\n"
        
        return output
    
    def _format_generic_results(self, data: Any) -> str:
        """Format generic results"""
        if hasattr(data, "to_dict"):
            return json.dumps(data.to_dict(), indent=2, default=str)
        elif hasattr(data, "__dict__"):
            return json.dumps(data.__dict__, indent=2, default=str)
        else:
            return str(data)
    
    def _load_context(self):
        """Load context from file if exists"""
        try:
            with open("/Users/ocm/.openclaw/workspace/arp-v23/context.json", "r") as f:
                ctx = json.load(f)
                self.context = ConversationContext(**ctx)
        except FileNotFoundError:
            pass
    
    def _save_context(self):
        """Save context to file"""
        try:
            with open("/Users/ocm/.openclaw/workspace/arp-v23/context.json", "w") as f:
                json.dump({
                    "current_disease": self.context.current_disease,
                    "current_target": self.context.current_target,
                    "conversation_history": self.context.conversation_history[-10:],  # Keep last 10
                }, f, indent=2)
        except Exception:
            pass
    
    def get_status(self) -> str:
        """Get current agent status"""
        tools = self.registry.get_all_tools()
        return f"""
🤖 **ARP v23 Leader Agent Status**

**Current Context:**
- Disease: {self.context.current_disease or 'None'}
- Target: {self.context.current_target or 'None'}

**Available Tools:** {len(tools)}
"""
    
    def list_tools(self) -> str:
        """List all available tools"""
        tools = self.registry.get_all_tools()
        
        output = "🔧 **Available Tools**\n\n"
        
        for tool in tools:
            output += f"**{tool.name}** ({tool.version})\n"
            output += f"  {tool.description}\n"
            output += f"  Tags: {', '.join(tool.tags)}\n\n"
        
        return output


# Convenience function
def chat(message: str) -> str:
    """Simple chat interface"""
    agent = LeaderAgent()
    return agent.process(message)
