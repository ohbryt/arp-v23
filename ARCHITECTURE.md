# ARP v23 - Unified Drug Discovery Platform

**Version**: 23.0.0  
**Architecture**: Leader Agent + Tool Router + Unified Pipeline  
**Goal**: Single chat interface that routes to appropriate tools from v1-v22

---

## Concept

```
User Chat → Leader Agent → Task Classification → Tool Router → Execute → Synthesize → Response
```

### Leader Agent Responsibilities:
1. **Understand intent** - What does the user want?
2. **Classify task type** - Literature? Screening? Generation? Analysis?
3. **Route to tools** - Which ARP modules to use?
4. **Synthesize results** - Combine outputs coherently
5. **Maintain context** - Remember conversation state

---

## Task Classification Matrix

| User Intent | Task Type | Primary Tools | Output |
|-------------|-----------|---------------|--------|
| "연구해줘" / "research" | Research Loop | v4-v7 KG-CoT, Literature | Report |
| "후보 찾아줘" / "find candidates" | Target → Candidate | v22 Engine 1/2/3 | Ranked list |
| "분자 생성해줘" / "generate" | De Novo | v18 EnhancedDeNovo | Molecules |
| " 文献 리뷰" / "literature review" | Literature | v13 Hyperbrowser, PubMed | Summary |
| "分析해줘" / "analyze" | Analysis | v10-v14 Scoring | Scores |
| "비교해줘" / "compare" | Comparison | Cross-version | Table |
| "실험 설계" / "design experiment" | Hypothesis | v7 KG-CoT | Protocol |

---

## Tool Registry

### Core Tools (v22)
```python
TOOLS = {
    # Target Discovery
    "target_prioritization": {
        "module": "arp_v22.pipeline",
        "function": "run_pipeline",
        "input": "disease, top_n",
        "output": "PipelineResult"
    },
    
    # Modality Routing  
    "modality_routing": {
        "module": "arp_v22.core.modality_routing",
        "function": "ModalityRouter.route_target",
        "input": "target, disease",
        "output": "RoutingResult"
    },
    
    # Candidate Generation
    "candidate_generation": {
        "module": "arp_v22.core.candidate_engine",
        "function": "CandidateEngine.generate_candidates",
        "input": "gene, disease, modality",
        "output": "CandidateRankingResult"
    },
    
    # Virtual Screening
    "virtual_screening": {
        "module": "arp_v22.screening",
        "function": "run_screening",
        "input": "method, targets, library",
        "output": "ScreeningHits"
    },
    
    # Literature Research
    "literature_research": {
        "module": "arp_v22.core.literature_integrator",
        "function": "LiteratureIntegrator.get_target_literature",
        "input": "gene, disease, max_articles",
        "output": "LiteratureResult"
    },
}
```

### Specialized Tools (v10-v18)
```python
SPECIALIZED_TOOLS = {
    # De Novo Generation (v18)
    "de_novo_generation": {
        "module": "arp_v18.EnhancedDeNovoGenerator",
        "function": "generate",
        "input": "pathways, count",
        "output": "MoleculeList"
    },
    
    # RL Refinement (v12)
    "rl_refinement": {
        "module": "arp_v12.cellfluxrl_refiner",
        "function": "refine_candidates",
        "input": "candidates, iterations",
        "output": "RefinedCandidates"
    },
    
    # NIIA Memory (v13)
    "workspace_memory": {
        "module": "arp_v13.arp_niia",
        "function": "NIIA.remember/recall",
        "input": "text/query",
        "output": "MemoryResult"
    },
    
    # Token-Mol (v14)
    "token_mol_scoring": {
        "module": "arp_v14.tokenmol",
        "function": "TokenMolWrapper.score",
        "input": "smiles",
        "output": "TokenScore"
    },
    
    # KG-CoT Reasoning (v7)
    "knowledge_graph_cot": {
        "module": "arp_v7.kg_cot",
        "function": " KGCoT.reason",
        "input": "hypothesis, evidence",
        "output": "ReasoningChain"
    },
}
```

---

## Leader Agent Design

```python
class LeaderAgent:
    """
    Unified leader agent for ARP v23.
    Classifies user intent and routes to appropriate tools.
    """
    
    def __init__(self):
        self.tool_registry = self._load_tool_registry()
        self.conversation_state = {}
        self.task_history = []
    
    def process(self, user_message: str) -> str:
        """Main entry point for user messages"""
        
        # 1. Classify intent
        task_type = self._classify_intent(user_message)
        
        # 2. Extract entities (genes, diseases, compounds)
        entities = self._extract_entities(user_message)
        
        # 3. Plan execution path
        execution_plan = self._plan_execution(task_type, entities)
        
        # 4. Execute with progress updates
        results = self._execute_plan(execution_plan)
        
        # 5. Synthesize response
        response = self._synthesize(task_type, results)
        
        # 6. Update context
        self._update_context(task_type, entities, results)
        
        return response
    
    def _classify_intent(self, message: str) -> str:
        """Classify user intent into task type"""
        keywords = {
            "research": ["연구", "research", "리서치"],
            "candidates": ["후보", "candidate", "타겟", "찾아"],
            "generate": ["생성", "generate", "합성", "design"],
            "literature": ["문헌", "literature", "논문", "검토"],
            "analyze": ["분석", "analyze", "평가"],
            "compare": ["비교", "compare", "대比"],
            "experiment": ["실험", "experiment", "프로토콜"],
        }
        
        message_lower = message.lower()
        for intent, kws in keywords.items():
            if any(kw in message_lower for kw in kws):
                return intent
        
        return "general"
```

---

## Execution Modes

### Single Tool Mode
```
User: "NR1H4 타겟후보 찾아줘"
Leader: → target_prioritization → NR1H4 candidates
```

### Sequential Mode
```
User: "MTOR 관련文献 리뷰하고후보 生成해줘"
Leader: → literature_research(MTOR) → de_novo_generation(MTOR pathways) → synthesize
```

### Parallel Mode
```
User: "MASLD, Sarcopenia, Lung Fibrosis 비교해줘"
Leader: → [pipeline(MASLD), pipeline(Sarcopenia), pipeline(Lung Fibrosis)] → compare
```

---

## Conversation Examples

### Example 1: Target Discovery
```
User: MASLD에서 fibrogenesis 관련 타겟후보 찾아줘
Leader: [ MASLD Pipeline 실행중... ]
  → Engine 1: NR1H4, PPARA, NLRP3 평가
  → Engine 2: Modality routing
  → Engine 3: Candidate generation
  → Top candidates with scores

Top Targets:
1. NR1H4 (0.78) - FXR agonist target
2. PPARA (0.75) - Nuclear receptor
3. NLRP3 (0.72) - Inflammasome
```

### Example 2: Literature + Generation
```
User: MSTN에 대한 最新文献과 함께 de novo peptide 生成해줘
Leader: [ 동시 작업중... ]
  → Literature research: MSTN 관련 논문 10편
  → De novo generation: 10개 peptide candidates

Results:
- Literature: MSTN inhibitors for sarcopenia (2024)
- Generated peptides: MSTN-001 ~ MSTN-010
```

### Example 3: Multi-Disease Comparison
```
User: Sarcopenia vs Heart Failure 타겟 비교해줘
Leader: [ Parallel comparison running... ]

Comparison Table:
| Target | Sarcopenia Score | Heart Failure Score |
|--------|------------------|---------------------|
| MTOR   | 0.82 | 0.65 |
| FOXO1  | 0.78 | 0.71 |
| AMPK   | 0.75 | 0.80 |
```

---

## Implementation Phases

### Phase 1: Core Framework
- [x] Leader Agent class skeleton
- [x] Tool registry structure
- [x] Task classification matrix
- [ ] Basic intent parsing
- [ ] Simple routing

### Phase 2: Tool Integration
- [ ] Import v22 core tools
- [ ] Import v18 de novo
- [ ] Import v13 NIIA memory
- [ ] Test routing

### Phase 3: Chat Interface
- [ ] Telegram/CLI interface
- [ ] Progress streaming
- [ ] Result formatting

### Phase 4: Advanced Features
- [ ] Multi-tool orchestration
- [ ] Result caching
- [ ] Learning from feedback

---

## File Structure

```
arp-v23/
├── __init__.py
├── leader_agent.py          # Main agent
├── tool_registry.py         # Tool definitions
├── task_classifier.py       # Intent classification
├── executors/
│   ├── __init__.py
│   ├── pipeline_executor.py  # v22 pipeline
│   ├── denovo_executor.py   # v18 de novo
│   ├── literature_executor.py # v13 Hyperbrowser
│   └── memory_executor.py    # v13 NIIA
├── synthesizers/
│   ├── __init__.py
│   └── result_synthesizer.py
├── cli.py                   # Chat interface
├── config.py
└── README.md
```

---

## Integration Map (v1-v22)

| Version | Key Feature | v23 Integration |
|---------|------------|-----------------|
| v4-v7 | KG-CoT, LightRAG | knowledge_graph_cot tool |
| v10 | Pharmacophore, BM25 | pharamcophore_matching |
| v12 | CellFluxRL | rl_refinement |
| v13 | NIIA, Hyperbrowser | workspace_memory, literature_research |
| v14 | Token-Mol | token_mol_scoring |
| v18 | EnhancedDeNovo | de_novo_generation |
| v19 | Autorun x50 | batch_experiments |
| v22 | 3-Engine Pipeline | target_prioritization, candidate_generation |

---

*This is a design document. Implementation pending.*
