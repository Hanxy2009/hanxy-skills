"""
Prompt Optimizer for Video Generation — Enhances user prompts for better video quality.

Supports both Chinese and English input, and optimizes for specific styles.
"""

from typing import Optional


class VideoPromptOptimizer:
    """Optimizes video generation prompts for quality and specificity."""
    
    # Style presets
    STYLE_PRESETS = {
        "documentary": {
            "prefix": "Cinematic nature documentary footage, ",
            "suffix": ", National Geographic style, BBC Earth quality, 4K ultra HD, photorealistic, highly detailed textures, professional color grading",
            "camera": "slow sweeping camera movement, steady shot, ",
            "lighting": "natural lighting, "
        },
        "cinematic": {
            "prefix": "Cinematic shot, ",
            "suffix": ", film grain, cinematic color grading, shallow depth of field, anamorphic lens flare, movie quality",
            "camera": "cinematic composition, ",
            "lighting": "dramatic lighting, "
        },
        "anime": {
            "prefix": "Anime style animation, ",
            "suffix": ", Studio Ghibli inspired, vibrant colors, beautiful artwork, 2D animation style",
            "camera": "dynamic camera angles, ",
            "lighting": "soft ambient lighting, "
        },
        "realistic": {
            "prefix": "Photorealistic, hyper-detailed, ",
            "suffix": ", 8K resolution, ultra realistic, lifelike textures, ray tracing, global illumination",
            "camera": "professional cinematography, ",
            "lighting": "studio lighting, "
        },
        "dreamy": {
            "prefix": "Dreamy ethereal scene, ",
            "suffix": ", soft focus, bokeh, magical atmosphere, pastel colors, dreamlike quality",
            "camera": "slow floating movement, ",
            "lighting": "soft diffused light, "
        }
    }
    
    # Scene enhancement keywords by type
    SCENE_ENHANCEMENTS = {
        "nature": "lush vegetation, wildlife, atmospheric haze, wind in trees",
        "ocean": "crystal clear water, caustics light patterns, bubbles, marine life",
        "city": "urban architecture, traffic lights, reflections on wet streets, skyline",
        "space": "stars, nebulae, cosmic dust, lens flare, zero gravity",
        "forest": "sunbeams through canopy, mossy ground, ferns, dappled light",
        "sunset": "golden hour, warm orange and pink hues, long shadows, silhouettes",
        "underwater": "light rays piercing surface, floating particles, blue gradient"
    }
    
    # Camera movement options
    CAMERA_MOVEMENTS = [
        "slow pan left to right",
        "slow pan right to left",
        "aerial drone shot descending",
        "aerial drone shot ascending",
        "push in slowly",
        "pull back slowly",
        "tracking shot following subject",
        "orbiting around subject",
        "static steady shot",
        "slow tilt up",
        "slow tilt down"
    ]
    
    def __init__(self):
        pass
    
    def optimize(
        self,
        prompt: str,
        style: str = "documentary",
        camera_movement: str = None,
        scene_type: str = None,
        duration: int = 5
    ) -> str:
        """Optimize a video generation prompt.
        
        Args:
            prompt: The user's original prompt (Chinese or English)
            style: Style preset (documentary, cinematic, anime, realistic, dreamy)
            camera_movement: Camera movement description (auto-selected if None)
            scene_type: Scene type for enhancements (nature, ocean, city, forest, etc.)
            duration: Video duration in seconds (affects pacing description)
        
        Returns:
            Optimized English prompt string
        """
        # Get style preset
        preset = self.STYLE_PRESETS.get(style.lower(), self.STYLE_PRESETS["documentary"])
        
        # Auto-detect scene type if not provided
        if scene_type is None:
            scene_type = self._detect_scene_type(prompt)
        
        # Auto-select camera movement if not provided
        if camera_movement is None:
            camera_movement = self._select_camera_movement(prompt, scene_type)
        
        # Build enhanced prompt
        enhanced = prompt
        
        # Add scene enhancements
        if scene_type and scene_type.lower() in self.SCENE_ENHANCEMENTS:
            enhancement = self.SCENE_ENHANCEMENTS[scene_type.lower()]
            enhanced += f", {enhancement}"
        
        # Add camera movement
        enhanced += f", {camera_movement}"
        
        # Add style prefix and suffix
        enhanced = preset["prefix"] + enhanced + preset["suffix"]
        
        # Add lighting from preset
        enhanced += f", {preset['lighting']}"
        
        return enhanced
    
    def _detect_scene_type(self, prompt: str) -> Optional[str]:
        """Auto-detect scene type from prompt keywords."""
        prompt_lower = prompt.lower()
        
        keywords = {
            "ocean": ["海洋", "海", "ocean", "sea", "underwater", "深海", "珊瑚", "coral", "鱼", "fish", "whale", "鲸"],
            "forest": ["森林", "forest", "树", "tree", "wood", "丛林", "jungle"],
            "nature": ["自然", "nature", "风景", "landscape", "山", "mountain", "谷", "valley"],
            "sunset": ["日落", "sunset", "日出", "sunrise", "黄昏", "dawn", "dusk", "金色", "golden"],
            "city": ["城市", "city", "建筑", "building", "街道", "street", "urban"],
            "space": ["太空", "space", "宇宙", "星", "star", "planet", "nebula"],
            "underwater": ["水下", "海底", "underwater", "潜水", "diving", "深海"]
        }
        
        for scene_type, kw_list in keywords.items():
            for kw in kw_list:
                if kw in prompt_lower:
                    return scene_type
        
        return None
    
    def _select_camera_movement(self, prompt: str, scene_type: Optional[str]) -> str:
        """Select appropriate camera movement based on scene type."""
        if scene_type in ("aerial", "drone", "鸟瞰", "航拍"):
            return "aerial drone shot, slow forward movement"
        
        if scene_type in ("ocean", "underwater"):
            return "slow gliding movement through water, steady camera"
        
        if scene_type in ("sunset", "sunrise"):
            return "slow pan across the horizon, golden hour lighting"
        
        if scene_type in ("forest", "nature"):
            return "slow tracking shot through the scene, immersive perspective"
        
        if scene_type == "city":
            return "slow establishing shot, camera slowly panning"
        
        # Default
        return "slow smooth camera movement, cinematic composition"
    
    def get_available_styles(self) -> list:
        """Return list of available style presets."""
        return list(self.STYLE_PRESETS.keys())
    
    def get_style_description(self, style: str) -> str:
        """Get human-readable description of a style."""
        descriptions = {
            "documentary": "纪录片风格 — National Geographic/BBC Earth 品质，自然写实",
            "cinematic": "电影风格 — 电影级调色、浅景深、胶片质感",
            "anime": "动漫风格 — 吉卜力风格动画，色彩鲜艳",
            "realistic": "写实风格 — 超写实、8K画质、光线追踪",
            "dreamy": "梦幻风格 — 柔焦、散景、魔幻氛围"
        }
        return descriptions.get(style.lower(), style)


# Quick test
if __name__ == "__main__":
    optimizer = VideoPromptOptimizer()
    
    test_prompts = [
        ("帝王蝶迁徙的秋天森林", "documentary"),
        ("深海珊瑚礁和热带鱼", "documentary"),
        ("城市夜景", "cinematic"),
    ]
    
    for prompt, style in test_prompts:
        print(f"\n原始: {prompt}")
        optimized = optimizer.optimize(prompt, style=style)
        print(f"优化 ({style}):")
        print(f"  {optimized[:200]}...")
