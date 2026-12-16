"""python -m app.file_risk: local build, verify and read-only serve."""
import argparse
import json

from .core import build_bundle, verify_bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build")
    for flag in ("repo", "revision", "out"):
        build.add_argument("--" + flag, required=True)
    for flag in ("sonar-measures", "sonar-issues", "model-id", "model-revision", "local-model-path"):
        build.add_argument("--" + flag)
    build.add_argument("--max-methods", type=int, default=200)
    build.add_argument("--experimental-ai", action="store_true")
    build.add_argument("--actionable", action="store_true", help="Use source-backed maintenance review priority")
    verify = commands.add_parser("verify")
    verify.add_argument("bundle")
    serve = commands.add_parser("serve")
    serve.add_argument("--registry", required=True)
    serve.add_argument("--port", type=int, default=8765)
    args = vars(parser.parse_args())
    command = args.pop("command")
    if command == "build":
        result = build_bundle(**args)
    elif command == "verify":
        result = verify_bundle(args["bundle"])["manifest"]
    else:
        from .api import create_server
        server = create_server(**args)
        print(f"File Risk Explorer: http://127.0.0.1:{server.server_port}/file-risk", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
