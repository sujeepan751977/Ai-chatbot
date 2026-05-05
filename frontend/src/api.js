import axios from 'axios';

const API_BASE_URL = 'http://localhost:5000/api';

export const chatWithBot = async (message) => {
    const response = await axios.post(`${API_BASE_URL}/chat`, { message });
    return response.data;
};

export const getTasks = async () => {
    const response = await axios.get(`${API_BASE_URL}/tasks`);
    return response.data;
};

export const completeTask = async (taskId) => {
    const response = await axios.patch(`${API_BASE_URL}/tasks/${taskId}`);
    return response.data;
};

export const deleteTask = async (taskId) => {
    const response = await axios.delete(`${API_BASE_URL}/tasks/${taskId}`);
    return response.data;
};

export const getProfile = async () => {
    const response = await axios.get(`${API_BASE_URL}/profile`);
    return response.data;
};

export const getInsights = async () => {
    const response = await axios.get(`${API_BASE_URL}/insights`);
    return response.data;
};
