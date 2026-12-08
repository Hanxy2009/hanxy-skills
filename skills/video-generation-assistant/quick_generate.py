"""
Quick Video Generator — One-click video generation using MiniMaxH3 MCP.

Usage:
    python quick_generate.py "your prompt here" --style documentary --duration 5

This script handles the full workflow: optimize prompt -> submit -> wait -> report.
"""

import sys
import argparse
import time

sys.path.insert(0, 'i:/AI/files/video-gen-skill')
sys.path.insert(0, 'i:/AI/files')

from minimaxh3_generator import MiniMaxH3Generator
from prompt_optimizer import VideoPromptOptimizer


def main():
    parser = argparse.ArgumentParser(description="Quick video generation via MiniMaxH3 MCP")
    parser.add_argument("prompt", help="Video description prompt")
    parser.add_argument("--workflow", default="monarch_butterfly_t2v", 
                        help="Workflow name (default: monarch_butterfly_t2v)")
    parser.add_argument("--style", default="documentary",
                        choices=["documentary", "cinematic", "anime", "realistic", "dreamy"],
                        help="Visual style (default: documentary)")
    parser.add_argument("--duration", type=int, default=5,
                        help="Video duration in seconds (default: 5)")
    parser.add_argument("--resolution", default="768P",
                        help="Video resolution (default: 768P)")
    parser.add_argument("--ratio", default="16:9",
                        help="Aspect ratio (default: 16:9)")
    parser.add_argument("--seed", type=int, default=None,
                        help="Random seed (default: random)")
    parser.add_argument("--no-wait", action="store_true",
                        help="Don't wait for completion, just submit")
    parser.add_argument("--timeout", type=int, default=300,
                        help="Max wait time in seconds (default: 300)")
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("🎬 MiniMaxH3 MCP Video Generator")
    print("=" * 60)
    
    # Step 1: Optimize prompt
    print("\n📝 Optimizing prompt...")
    optimizer = VideoPromptOptimizer()
    optimized_prompt = optimizer.optimize(
        args.prompt,
        style=args.style,
        duration=args.duration
    )
    print(f"   Original: {args.prompt}")
    print(f"   Style: {args.style}")
    print(f"   Optimized: {optimized_prompt[:100]}...")
    
    # Step 2: Generate video
    print(f"\n🚀 Submitting video generation task...")
    with MiniMaxH3Generator() as gen:
        # Check server
        if not gen.check_server_status():
            print("❌ Error: Cannot connect to MCP server")
            print("   Make sure ComfyUI MCP Server is running on port 8189")
            print("   Start with: i:/AI/files/start_comfyui_mcp_server.bat")
            sys.exit(1)
        
        prompt_id = gen.generate_video(
            workflow=args.workflow,
            prompt=optimized_prompt,
            duration=args.duration,
            resolution=args.resolution,
            ratio=args.ratio,
            seed=args.seed,
            watermark=False,
            is_async=True
        )
        
        print(f"   ✅ Task submitted!")
        print(f"   Prompt ID: {prompt_id}")
        
        if args.no_wait:
            print(f"\n⏭️  Not waiting for completion.")
            print(f"   Check status later with:")
            print(f"   python check_status.py {prompt_id}")
            return
        
        # Step 3: Wait for result
        print(f"\n⏳ Waiting for video generation (timeout: {args.timeout}s)...")
        start_time = time.time()
        last_status = ""
        
        result = gen.wait_for_result(
            prompt_id,
            timeout=args.timeout,
            poll_interval=10
        )
        
        elapsed = int(time.time() - start_time)
        
        if result is None:
            print(f"\n⏰ Timeout after {elapsed}s. Video may still be generating.")
            print(f"   Check status with prompt_id: {prompt_id}")
            return
        
        if isinstance(result, str):
            print(f"\n❌ Error: {result}")
            return
        
        # Step 4: Report results
        output_files = gen.get_output_files(result)
        
        print(f"\n✅ Video generated successfully in {elapsed}s!")
        print(f"   Output files: {len(output_files)}")
        for f in output_files:
            print(f"   - {f}")
        
        output_dir = gen.get_output_dir()
        print(f"\n📁 Output directory: {output_dir}")
        print(f"   Full path: {output_dir}\\{output_files[0] if output_files else ''}")
    
    print("\n" + "=" * 60)
    print("Done!")
    print("=" * 60)


if __name__ == "__main__":
    main()
