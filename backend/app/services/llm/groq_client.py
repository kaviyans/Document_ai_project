import asyncio
from typing import Optional, List, Dict, Any
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI
from langchain.messages import HumanMessage, SystemMessage, AIMessage

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class GroqClient:
    
    def __init__(self):
        self._llm: Optional[ChatGroq] = None
        self._fallback_llm: Optional[ChatOpenAI] = None
        self._initialized = False
        self._use_fallback = False
    
    async def initialize(self) -> None:
        if self._initialized:
            return
        
        try:
            if not settings.GROQ_API_KEY:
                raise ValueError("GROQ_API_KEY is not set")
            
            self._llm = ChatGroq(
                groq_api_key=settings.GROQ_API_KEY,
                model_name=settings.GROQ_MODEL,
                temperature=settings.GROQ_TEMPERATURE,
                max_tokens=settings.GROQ_MAX_TOKENS,
            )
            
            if settings.FYRA_API_KEY:
                self._fallback_llm = ChatOpenAI(
                    model=settings.FYRA_MODEL,
                    temperature=settings.GROQ_TEMPERATURE,
                    openai_api_base=settings.FYRA_API_BASE,
                    openai_api_key=settings.FYRA_API_KEY,
                )
                logger.info(f"Fyra fallback LLM initialized with model: {settings.FYRA_MODEL}")
            
            self._initialized = True
            logger.info(f"Groq client initialized with model: {settings.GROQ_MODEL}")
            
        except Exception as e:
            logger.error(f"Failed to initialize Groq client: {str(e)}")
            raise
    
    def _get_active_llm(self):
        if self._use_fallback and self._fallback_llm:
            return self._fallback_llm
        return self._llm
    
    @property
    def llm(self) -> ChatGroq:
        if not self._llm:
            raise RuntimeError("Groq client not initialized")
        return self._llm
    
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None
    ) -> str:
        if not self._initialized:
            await self.initialize()
        
        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        
        try:
            llm = self._llm
            if temperature is not None:
                llm = ChatGroq(
                    groq_api_key=settings.GROQ_API_KEY,
                    model_name=settings.GROQ_MODEL,
                    temperature=temperature,
                    max_tokens=settings.GROQ_MAX_TOKENS,
                )
            
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: llm.invoke(messages)
            )
            
            self._use_fallback = False
            return response.content
            
        except Exception as e:
            logger.warning(f"Groq LLM failed: {str(e)}, trying fallback...")
            
            if self._fallback_llm:
                try:
                    fallback_llm = self._fallback_llm
                    if temperature is not None:
                        fallback_llm = ChatOpenAI(
                            model=settings.FYRA_MODEL,
                            temperature=temperature,
                            openai_api_base=settings.FYRA_API_BASE,
                            openai_api_key=settings.FYRA_API_KEY,
                        )
                    
                    loop = asyncio.get_event_loop()
                    response = await loop.run_in_executor(
                        None,
                        lambda: fallback_llm.invoke(messages)
                    )
                    
                    self._use_fallback = True
                    logger.info("Successfully used Fyra fallback LLM")
                    return response.content
                    
                except Exception as fallback_error:
                    logger.error(f"Fallback LLM also failed: {str(fallback_error)}")
                    raise fallback_error
            else:
                logger.error(f"LLM generation failed and no fallback available: {str(e)}")
                raise
    
    async def generate_with_context(
        self,
        query: str,
        context: str,
        system_prompt: str,
        chat_history: Optional[List[Dict[str, str]]] = None
    ) -> str:
        if not self._initialized:
            await self.initialize()
        
        messages = [SystemMessage(content=system_prompt)]
        
        if chat_history:
            for msg in chat_history[-5:]:
                if msg["role"] == "user":
                    messages.append(HumanMessage(content=msg["content"]))
                elif msg["role"] == "assistant":
                    messages.append(AIMessage(content=msg["content"]))
        
        final_prompt = f"""Context Information:
{context}

---

User Question: {query}

Please answer the question based ONLY on the provided context. If the information is not present in the context, say so clearly."""
        
        messages.append(HumanMessage(content=final_prompt))
        
        try:
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self._llm.invoke(messages)
            )
            
            self._use_fallback = False
            return response.content
            
        except Exception as e:
            logger.warning(f"Groq context generation failed: {str(e)}, trying fallback...")
            
            if self._fallback_llm:
                try:
                    loop = asyncio.get_event_loop()
                    response = await loop.run_in_executor(
                        None,
                        lambda: self._fallback_llm.invoke(messages)
                    )
                    
                    self._use_fallback = True
                    logger.info("Successfully used Fyra fallback for context generation")
                    return response.content
                    
                except Exception as fallback_error:
                    logger.error(f"Fallback context generation also failed: {str(fallback_error)}")
                    raise fallback_error
            else:
                logger.error(f"Context-aware generation failed and no fallback available: {str(e)}")
                raise
    
    async def classify_intent(self, query: str, context_info: str) -> Dict[str, Any]:
        if not self._initialized:
            await self.initialize()
        
        from app.services.llm.prompts import INTENT_CLASSIFICATION_PROMPT
        
        prompt = INTENT_CLASSIFICATION_PROMPT.format(
            query=query,
            context_info=context_info
        )
        
        response = await self.generate(
            prompt=prompt,
            temperature=0.1
        )
        
        return self._parse_intent_response(response)
    
    def _parse_intent_response(self, response: str) -> Dict[str, Any]:
        import json
        
        try:
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0].strip()
            elif "```" in response:
                json_str = response.split("```")[1].split("```")[0].strip()
            else:
                json_str = response.strip()
            
            return json.loads(json_str)
        except Exception as e:
            logger.warning(f"Failed to parse intent response: {str(e)}")
            return {
                "intent": "text_document_query",
                "confidence": 0.5,
                "reasoning": "Could not parse intent, defaulting to text query"
            }
    
    def is_available(self) -> bool:
        return self._initialized and self._llm is not None


groq_client = GroqClient()


async def get_groq_client() -> GroqClient:
    if not groq_client._initialized:
        await groq_client.initialize()
    return groq_client
