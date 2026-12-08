"""
MiniMaxH3 MCP Video Generator — Helper module for video-generation-assistant skill.

Provides easy-to-use functions for generating videos via ComfyUI MCP Server
with MiniMaxH3 API nodes.

Usage:
    from minimaxh3_generator import MiniMaxH3Generator
    
    gen = MiniMaxH3Generator()
    
    # List workflows
    workflows = gen.list_workflows()
    
    # Generate video (async)
    prompt_id = gen.generate_video(
        workflow="monarch_butterfly_t2v",
        prompt="A beautiful sunset over the ocean",
        duration=5
    )
    
    # Wait for result
    result = gen.wait_for_result(prompt_id, timeout=300)
"""

import sys
import time
import json
from typing import Dict, Any, List, Optional

sys.path.insert(0, 'i:/AI/files')
from comfyui_mcp_client import ComfyUIMCPClient


class MiniMaxH3Generator:
    """High-level wrapper for MiniMaxH3 video generation via MCP."""
    
    def __init__(self, base_url: str = "http://127.0.0.1:8189/mcp/"):
        self.client = ComfyUIMCPClient(base_url)
        self._workflow_cache = {}
    
    def list_workflows(self) -> List[Dict[str, Any]]:
        """Get list of available workflows."""
        catalog = self.client.get_workflows_catalog()
        if isinstance(catalog, list):
            return catalog
        return []
    
    def get_workflow_params(self, workflow_name: str) -> Dict[str, Any]:
        """Get parameter schema for a workflow (cached)."""
        if workflow_name in self._workflow_cache:
            return self._workflow_cache[workflow_name]
        
        result = self.client.mount_workflow(workflow_name)
        if isinstance(result, dict):
            self._workflow_cache[workflow_name] = result
        return result
    
    def generate_video(
        self,
        workflow: str,
        prompt: str,
        duration: int = 5,
        resolution: str = "768P",
        ratio: str = "16:9",
        seed: int = None,
        watermark: bool = False,
        is_async: bool = True
    ) -> str:
        """Generate a video and return the prompt_id.
        
        Args:
            workflow: Name of the workflow to use
            prompt: Video description (English recommended)
            duration: Video duration in seconds (default 5)
            resolution: Video resolution (e.g., "768P")
            ratio: Aspect ratio (e.g., "16:9")
            seed: Random seed (None for random)
            watermark: Whether to add watermark
            is_async: If True, return immediately; if False, wait for completion
        
        Returns:
            prompt_id string
        """
        # Get params to find the correct node_id for each parameter
        params_info = self.get_workflow_params(workflow)
        
        # Build parameters dict
        parameters = {}
        
        # Find the T2V node and its parameter keys
        configurable = params_info.get('configurable_parameters', [])
        for param_group in configurable:
            node_id = param_group.get('node_id', '')
            for p in param_group.get('parameters', []):
                param_name = p['parameter']
                if param_name.endswith('_prompt'):
                    parameters[param_name] = prompt
                elif param_name.endswith('_duration'):
                    parameters[param_name] = duration
                elif param_name.endswith('_resolution'):
                    parameters[param_name] = resolution
                elif param_name.endswith('_ratio'):
                    parameters[param_name] = ratio
                elif param_name.endswith('_seed'):
                    parameters[param_name] = seed if seed is not None else p.get('default_value', 42)
                elif param_name.endswith('_watermark'):
                    parameters[param_name] = watermark
        
        # Fallback: use explicit keys if workflow is known
        if not parameters and workflow == "monarch_butterfly_t2v":
            parameters = {
                "3_prompt": prompt,
                "3_duration": duration,
                "3_resolution": resolution,
                "3_ratio": ratio,
                "3_seed": seed if seed is not None else 42,
                "3_watermark": watermark
            }
        
        result = self.client.queue_prompt(workflow, parameters, is_async=is_async)
        
        if isinstance(result, dict):
            return result.get('prompt_id', '')
        return ''
    
    def get_result(self, prompt_id: str) -> Optional[Dict[str, Any]]:
        """Get the result of a video generation task.
        
        Returns:
            Result dict if complete, None if still running, or error string
        """
        result = self.client.get_prompt_result(prompt_id)
        
        if isinstance(result, str):
            # Might be an error message
            if "not found" in result.lower() or "pending" in result.lower():
                return None
            return result
        
        return result
    
    def wait_for_result(
        self,
        prompt_id: str,
        timeout: int = 300,
        poll_interval: int = 10
    ) -> Optional[Dict[str, Any]]:
        """Wait for video generation to complete.
        
        Args:
            prompt_id: The prompt ID to wait for
            timeout: Maximum wait time in seconds
            poll_interval: Time between checks in seconds
        
        Returns:
            Result dict if successful, None if timeout
        """
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            result = self.get_result(prompt_id)
            
            if result is None:
                # Still running
                time.sleep(poll_interval)
                continue
            
            if isinstance(result, dict) and 'outputs' in result:
                return result
            
            # Might be an error
            if isinstance(result, str) and 'error' in result.lower():
                return result
            
            time.sleep(poll_interval)
        
        return None
    
    def get_output_files(self, result: Dict[str, Any]) -> List[str]:
        """Extract output file paths from result.
        
        Args:
            result: Result dict from get_result or wait_for_result
        
        Returns:
            List of output file paths/names
        """
        outputs = []
        if isinstance(result, dict) and 'outputs' in result:
            for node_id, node_outputs in result['outputs'].items():
                if 'videos' in node_outputs:
                    outputs.extend(node_outputs['videos'])
                if 'images' in node_outputs:
                    outputs.extend(node_outputs['images'])
        return outputs
    
    def get_output_dir(self) -> str:
        """Get the ComfyUI output directory path."""
        return r"i:\AI\files\ComfyUI\output"
    
    def check_server_status(self) -> bool:
        """Check if the MCP server is reachable."""
        try:
            status = self.client.get_system_status()
            return status is not None
        except Exception:
            return False
    
    def close(self):
        """Close the client connection."""
        self.client.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


# Quick test function
def test_generator():
    """Test the MiniMaxH3 generator."""
    print("Testing MiniMaxH3 Generator...")
    
    with MiniMaxH3Generator() as gen:
        # Check server
        print("1. Checking server status...")
        if gen.check_server_status():
            print("   ✅ Server is running")
        else:
            print("   ❌ Server not reachable")
            return
        
        # List workflows
        print("\n2. Available workflows:")
        workflows = gen.list_workflows()
        for wf in workflows:
            print(f"   - {wf['name']}")
        
        if workflows:
            first_wf = workflows[0]['name']
            print(f"\n3. Parameters for '{first_wf}':")
            params = gen.get_workflow_params(first_wf)
            configurable = params.get('configurable_parameters', [])
            for group in configurable:
                for p in group.get('parameters', []):
                    print(f"   {p['parameter']} = {p['default_value']}")


if __name__ == "__main__":
    test_generator()
