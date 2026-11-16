"""Repository analysis and documentation engine.

Pipeline (see pipeline.py):
    code_analysis_service        fetch changed source files by blob SHA, parse (AST / Tree-sitter), cache symbols
    dependency_analysis_service  resolve internal imports, map external packages to manifests and services
    architecture_analysis_service build and persist the codebase knowledge graph
    evidence_extraction_service  turn analysis into citable facts (file, symbol, lines, commit)
    documentation_generation_service  generate evidence-backed sections (static analysis + optional LLM)
    documentation_versioning_service  versions, change detection, section reuse, approval/publishing

Repository code is never executed. Source text is held in memory only while
parsing and is never persisted or sent to an LLM in bulk.
"""
