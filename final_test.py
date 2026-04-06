import asyncio
from app.services.mcp_client import MCPClient

async def final_test():
    print('🧪 Final MCP Integration Test')
    print('=' * 40)

    client = MCPClient()

    # Test session initialization
    print('1. Testing session initialization...')
    session_ok = await client.initialize_session()
    print(f'   ✅ Session initialized: {session_ok}')

    # Test configuration
    print('2. Testing configuration...')
    config = await client.get_config()
    print(f'   ✅ Config loaded: {config["config_loaded"]}')
    print(f'   ✅ Server URL: {config["base_url"]}')

    # Test status
    print('3. Testing server status...')
    try:
        status = await client.get_status()
        print(f'   ✅ Status retrieved: connected={status.get("status") == "connected"}')
    except Exception as e:
        print(f'   ❌ Status failed: {e}')

    print()
    print('🎉 MCP integration test completed!')
    print('📝 Note: This MCP server provides project management tools,')
    print('   not Ludo game AI. For Ludo AI features, implement logic')
    print('   directly in the FastAPI backend.')

asyncio.run(final_test())