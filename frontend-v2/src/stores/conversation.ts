import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { Conversation } from '@/types'
import { listConversations, createConversation, deleteConversation } from '@/api'

export const useConversationStore = defineStore('conversation', () => {
  const conversations = ref<Conversation[]>([])
  const loading = ref(false)

  async function fetchConversations() {
    loading.value = true
    try {
      conversations.value = await listConversations()
    } finally {
      loading.value = false
    }
  }

  async function addConversation(title?: string) {
    const conv = await createConversation({ title })
    conversations.value.unshift(conv)
    return conv
  }

  async function removeConversation(id: number) {
    await deleteConversation(String(id))
    conversations.value = conversations.value.filter(c => c.id !== id)
  }

  return {
    conversations,
    loading,
    fetchConversations,
    addConversation,
    removeConversation,
  }
})