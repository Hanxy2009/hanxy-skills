"""
Check video generation status.

Usage:
    python check_status.py <prompt_id>
"""

import sys
sys.path.insert(0, 'i:/AI/files/video-gen-skill')
sys.path.insert(0, 'i:/AI/files')

from minimaxh3_generator import MiniMaxH3Generator


def main():
    if len(sys.argv) < 2:
        print("Usage: python check_status.py <prompt_id>")
        sys.exit(1)
    
    prompt_id = sys.argv[1]
    
    print(f"Checking status for prompt: {prompt_id}")
    print()
    
    with MiniMaxH3Generator() as gen:
        result = gen.get_result(prompt_id)
        
        if result is None:
            print("⏳ Video is still being generated (or queued).")
            print("   Please wait and check again later.")
            return
        
        if isinstance(result, str):
            print(f"📋 Result: {result}")
            return
        
        if isinstance(result, dict):
            if 'outputs' in result:
                print("✅ Video generation complete!")
                print()
                output_files = gen.get_output_files(result)
                print(f"   Output files ({len(output_files)}):")
                for f in output_files:
                    print(f"   - {f}")
                print()
                print(f"   Location: {gen.get_output_dir()}")
            elif 'status' in result:
                print(f"   Status: {result['status']}")
            else:
                print(f"   Result keys: {list(result.keys())}")
                print(str(result)[:500])


if __name__ == "__main__":
    main()
