import argparse
import json
import logging
import sys
from time import perf_counter
from urllib.parse import urlparse

from .aspects import load_aspects
from .benchmark import run_benchmark
from .errors import PipelineError
from .loader import load_documents
from .ollama_chat import OllamaChatClient
from .pipeline import analyze_document
from .sinks import write_csv, write_jsonl
from .systemone import SystemOneClient
from .validation import validate_result


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="absa-emotion")
    commands = parser.add_subparsers(dest="command", required=True)
    analyze = commands.add_parser("analyze", help="Analyze Russian JSONL/CSV news through a local model runtime.")
    analyze.add_argument("--input", required=True, help="Input .jsonl or .csv")
    analyze.add_argument("--output-jsonl", required=True, help="Canonical aggregate JSONL")
    analyze.add_argument("--output-csv", required=True, help="Flattened mention CSV")
    analyze.add_argument("--aspects", default="config/aspects.json")
    analyze.add_argument("--entity-aspects", default="config/entity_aspects.json")
    analyze.add_argument("--endpoint", default="http://127.0.0.1:11434")
    analyze.add_argument("--model", default="nimble:9b-q4_K_M")
    analyze.add_argument(
        "--transport", choices=("systemone", "ollama-chat"), default="systemone",
        help="Use System One (default) or opt in to generic Ollama chat",
    )
    analyze.add_argument("--timeout", type=float, default=120.0, help="HTTP timeout per attempt in seconds")
    analyze.add_argument(
        "--classification-context", choices=("sentence", "document"), default="sentence",
        help="Classify the mention sentence (default) or full document with exact mention metadata",
    )
    analyze.add_argument(
        "--prompt-profile", choices=("p2", "p3-document"), default="p2",
        help="Use the default P2 prompt or opt in to the P3 document prompt",
    )
    analyze.add_argument(
        "--dedup-entities", action="store_true",
        help="Collapse only CABSAR/RuOpinionNE duplicate entity candidates, preferring CABSAR",
    )
    analyze.add_argument("--debug", action="store_true", help="Log IDs and decisions, never raw text")
    benchmark = commands.add_parser("benchmark", help="Evaluate canonical predictions against gold JSONL.")
    benchmark.add_argument("--gold", required=True, help="Gold annotations .jsonl")
    benchmark.add_argument("--predictions", required=True, help="Canonical predictions .jsonl")
    benchmark.add_argument("--report", required=True, help="Benchmark report JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if getattr(args, "debug", False) else logging.WARNING,
                        format="%(levelname)s %(message)s")
    try:
        if args.command == "benchmark":
            run_benchmark(args.gold, args.predictions, args.report)
            return 0
        if args.timeout <= 0:
            raise PipelineError("invalid_config", "Timeout must be positive.")
        if urlparse(args.endpoint).hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise PipelineError("invalid_config", "System One endpoint must be local.")
        themes, entities = load_aspects(args.aspects, args.entity_aspects)
        if len(themes) != 12:
            raise PipelineError("invalid_config", "Exactly 12 theme aspects are required.")
        documents = load_documents(args.input)
        client_class = OllamaChatClient if args.transport == "ollama-chat" else SystemOneClient
        client = client_class(args.endpoint, args.model, args.timeout)
        results = []
        for document in documents:
            started = perf_counter()
            result = analyze_document(
                document, themes, entities, client,
                classification_context=args.classification_context,
                dedup_entities=args.dedup_entities,
                prompt_profile=args.prompt_profile,
            )
            result["elapsed_ms"] = (perf_counter() - started) * 1000
            results.append(result)
        for result in results:
            validate_result(result)
        write_jsonl(results, args.output_jsonl)
        write_csv(results, args.output_csv)
        logging.getLogger(__name__).info("Processed %d document(s).", len(results))
        return 0
    except PipelineError as error:
        print(json.dumps(error.as_dict(), ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
