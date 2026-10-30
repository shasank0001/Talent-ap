# V2.1 control on MLX

V2.1 source at commit `5d33413`, run unchanged except for one port fix. MLX's JSON-schema decoder let the free-text `sections` field of `PolicySelection` drift into non-ID text. In `engine.answer_policy` the field was therefore restricted to `Literal[<real subsection IDs>]`, the same change V2.2 makes. Without the fix, every policy question failed on MLX regardless of version.

- **Model:** `mlx-community/gemma-4-e2b-it-4bit`, served by `mlx_vlm.server` 0.7.11 on 127.0.0.1:8081.
- **Settings:** temperature 0, 700 output tokens, 2 attempts.
- **Machine:** the same Apple-silicon Mac and settings as the V2.2 run in `../mlx_v2_2/`.
